import { NextRequest, NextResponse } from "next/server";
import {
  getVapidPublicKey,
  removePushSubscription,
  savePushSubscription,
} from "@/lib/web-push";

export async function GET() {
  return NextResponse.json({ publicKey: getVapidPublicKey() });
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const sub = body?.subscription;
    if (!sub?.endpoint || !sub?.keys?.p256dh || !sub?.keys?.auth) {
      return NextResponse.json(
        { status: "error", message: "Suscripción Web Push inválida." },
        { status: 400 }
      );
    }
    savePushSubscription(sub);
    return NextResponse.json({ status: "success", message: "Notificaciones activadas." });
  } catch (err: any) {
    return NextResponse.json(
      { status: "error", message: err?.message || "No se pudo guardar la suscripción." },
      { status: 400 }
    );
  }
}

export async function DELETE(request: NextRequest) {
  try {
    const body = await request.json();
    if (body?.endpoint) {
      removePushSubscription(String(body.endpoint));
    }
    return NextResponse.json({ status: "success" });
  } catch {
    return NextResponse.json({ status: "error" }, { status: 400 });
  }
}
