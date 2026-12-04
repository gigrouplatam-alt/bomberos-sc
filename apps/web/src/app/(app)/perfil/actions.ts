"use server";

import { redirect } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { requireAuth } from "@/lib/session";
import { isDemoMode } from "@/lib/demo-fixtures";
import { validarPoliticaPassword } from "@/lib/politica-password";

export type State = { error?: string; ok?: boolean };

export async function cambiarPassword(_prev: State, fd: FormData): Promise<State> {
  const actual = String(fd.get("password_actual") ?? "");
  const nueva = String(fd.get("password_nuevo") ?? "");
  const confirm = String(fd.get("password_confirm") ?? "");

  if (!actual || !nueva) return { error: "Completa todos los campos." };
  if (nueva !== confirm) return { error: "La nueva contraseña y su confirmación no coinciden." };
  const v = validarPoliticaPassword(nueva);
  if (v) return { error: v };

  if (isDemoMode()) {
    return { ok: true };
  }

  const token = await requireAuth();
  try {
    await api.post("/auth/change-password", { password_actual: actual, password_nuevo: nueva }, token);
  } catch (e) {
    if (e instanceof ApiError) return { error: e.message };
    return { error: "No se pudo cambiar la contraseña." };
  }
  redirect("/perfil?ok=1");
}
