import fs from "fs";
import path from "path";
import webpush from "web-push";

interface VapidKeys {
  publicKey: string;
  privateKey: string;
}

export interface PushPayload {
  title: string;
  body: string;
  tag?: string;
  url?: string;
}

const VAPID_FILE = path.join(process.cwd(), "config", "vapid-keys.json");
const SUBS_FILE = path.join(process.cwd(), "config", "push-subscriptions.json");

let configured = false;

function ensureConfigDir(): void {
  const dir = path.join(process.cwd(), "config");
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true });
  }
}

function getOrCreateVapidKeys(): VapidKeys {
  const envPub = process.env.VAPID_PUBLIC_KEY;
  const envPriv = process.env.VAPID_PRIVATE_KEY;
  if (envPub && envPriv) {
    return { publicKey: envPub, privateKey: envPriv };
  }

  ensureConfigDir();
  if (fs.existsSync(VAPID_FILE)) {
    try {
      const parsed = JSON.parse(fs.readFileSync(VAPID_FILE, "utf-8"));
      if (parsed?.publicKey && parsed?.privateKey) {
        return parsed;
      }
    } catch {
      // regenerar si está corrupto
    }
  }

  const generated = webpush.generateVAPIDKeys();
  fs.writeFileSync(VAPID_FILE, JSON.stringify(generated, null, 2), "utf-8");
  return generated;
}

function ensureWebPushConfigured(): VapidKeys {
  const keys = getOrCreateVapidKeys();
  if (!configured) {
    webpush.setVapidDetails(
      process.env.VAPID_SUBJECT || "mailto:cadit@uniminuto.edu.co",
      keys.publicKey,
      keys.privateKey
    );
    configured = true;
  }
  return keys;
}

export function getVapidPublicKey(): string {
  return ensureWebPushConfigured().publicKey;
}

export function loadPushSubscriptions(): webpush.PushSubscription[] {
  try {
    if (!fs.existsSync(SUBS_FILE)) return [];
    const raw = JSON.parse(fs.readFileSync(SUBS_FILE, "utf-8"));
    return Array.isArray(raw) ? raw : [];
  } catch {
    return [];
  }
}

function writePushSubscriptions(subs: webpush.PushSubscription[]): void {
  ensureConfigDir();
  fs.writeFileSync(SUBS_FILE, JSON.stringify(subs, null, 2), "utf-8");
}

export function savePushSubscription(sub: webpush.PushSubscription): void {
  if (!sub?.endpoint) return;
  const subs = loadPushSubscriptions().filter((s) => s.endpoint !== sub.endpoint);
  subs.push(sub);
  writePushSubscriptions(subs);
}

export function removePushSubscription(endpoint: string): void {
  if (!endpoint) return;
  const subs = loadPushSubscriptions().filter((s) => s.endpoint !== endpoint);
  writePushSubscriptions(subs);
}

export async function sendPushToAll(payload: PushPayload): Promise<void> {
  const subs = loadPushSubscriptions();
  if (subs.length === 0) return;

  ensureWebPushConfigured();
  const bodyStr = JSON.stringify({
    title: payload.title,
    body: payload.body,
    tag: payload.tag || "dsa-cadit",
    url: payload.url || "/",
  });

  const expiredEndpoints = new Set<string>();

  await Promise.all(
    subs.map(async (sub) => {
      try {
        await webpush.sendNotification(sub, bodyStr);
      } catch (err: any) {
        const status = err?.statusCode;
        if (status === 404 || status === 410) {
          expiredEndpoints.add(sub.endpoint);
        }
      }
    })
  );

  if (expiredEndpoints.size > 0) {
    writePushSubscriptions(subs.filter((s) => !expiredEndpoints.has(s.endpoint)));
  }
}
