import { spawn } from "child_process";
import crypto from "crypto";

export type JobPhase = "running" | "docs" | "done";

export interface JobRecord {
  jobId: string;
  key: string;
  sourceId: string;
  sourceName: string;
  action: "check" | "sync";
  phase: JobPhase;
  startedAt: number;
  finishedAt?: number;
  resultPayload?: Record<string, any>;
}

interface JobStore {
  jobs: Map<string, JobRecord>;
  activeByKey: Map<string, string>;
}

declare global {
  // eslint-disable-next-line no-var
  var __dsaJobStore: JobStore | undefined;
}

function getStore(): JobStore {
  if (!globalThis.__dsaJobStore) {
    globalThis.__dsaJobStore = {
      jobs: new Map<string, JobRecord>(),
      activeByKey: new Map<string, string>(),
    };
  }
  return globalThis.__dsaJobStore;
}

function pruneOldJobs(store: JobStore): void {
  const cutoff = Date.now() - 15 * 60 * 1000;
  for (const [id, job] of Array.from(store.jobs.entries())) {
    if (job.phase === "done" && (job.finishedAt || 0) < cutoff) {
      store.jobs.delete(id);
    }
  }
}

export function getJob(jobId: string): JobRecord | undefined {
  return getStore().jobs.get(jobId);
}

export function listActiveJobs(): JobRecord[] {
  const store = getStore();
  pruneOldJobs(store);
  return Array.from(store.jobs.values()).filter((j) => j.phase !== "done");
}

export function spawnCliProcess(opts: {
  pythonBin: string;
  cliArgs: string[];
  cwd: string;
  timeout: number;
}): Promise<{ stdout: string; stderr: string; hadError: boolean; timedOut: boolean; errorMessage: string }> {
  return new Promise((resolve) => {
    let stdout = "";
    let stderr = "";
    let settled = false;
    let timedOut = false;

    const child = spawn(opts.pythonBin, opts.cliArgs, {
      cwd: opts.cwd,
      windowsHide: true,
      stdio: ["ignore", "pipe", "pipe"],
    });

    const timer = setTimeout(() => {
      if (!settled) {
        timedOut = true;
        try {
          child.kill("SIGTERM");
        } catch {
          // ignorar si ya terminó
        }
      }
    }, opts.timeout);

    child.stdout?.on("data", (chunk: Buffer) => {
      stdout += chunk.toString("utf-8");
    });

    child.stderr?.on("data", (chunk: Buffer) => {
      stderr += chunk.toString("utf-8");
    });

    child.on("error", (err: Error) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve({
        stdout,
        stderr: stderr || err.message,
        hadError: true,
        timedOut,
        errorMessage: err.message,
      });
    });

    child.on("close", (code: number | null) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      const hadError = timedOut || code !== 0;
      resolve({
        stdout,
        stderr,
        hadError,
        timedOut,
        errorMessage: timedOut
          ? "Tiempo de espera agotado (timeout) al ejecutar el extractor."
          : code !== 0
            ? `El extractor finalizó con código ${code}.`
            : "",
      });
    });
  });
}

export function startBackgroundJob(opts: {
  sourceId: string;
  sourceName: string;
  action: "check" | "sync";
  runner: (setPhase: (phase: JobPhase) => void) => Promise<Record<string, any>>;
}): JobRecord {
  const store = getStore();
  pruneOldJobs(store);

  const key = `${opts.sourceId.toLowerCase()}:${opts.action}`;
  const existingId = store.activeByKey.get(key);
  if (existingId) {
    const existing = store.jobs.get(existingId);
    if (existing && existing.phase !== "done") {
      return existing;
    }
  }

  const jobId = crypto.randomUUID();
  const job: JobRecord = {
    jobId,
    key,
    sourceId: opts.sourceId,
    sourceName: opts.sourceName,
    action: opts.action,
    phase: "running",
    startedAt: Date.now(),
  };

  store.jobs.set(jobId, job);
  store.activeByKey.set(key, jobId);

  void (async () => {
    try {
      const payload = await opts.runner((phase) => {
        job.phase = phase;
      });
      job.resultPayload = payload;
    } catch (err: any) {
      job.resultPayload = {
        status: "warning",
        hadError: true,
        message: err?.message || "Error inesperado en el trabajo en segundo plano.",
        output: err?.message || "",
      };
    } finally {
      job.phase = "done";
      job.finishedAt = Date.now();
      if (store.activeByKey.get(key) === jobId) {
        store.activeByKey.delete(key);
      }
    }
  })();

  return job;
}
