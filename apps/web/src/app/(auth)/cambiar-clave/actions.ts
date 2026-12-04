"use server";

import { redirect } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { clearSession, getAccessToken } from "@/lib/session";
import { isDemoMode } from "@/lib/demo-fixtures";
import { validarPoliticaPassword } from "@/lib/politica-password";

export type EstadoCambioClave = { error?: string };

/** Mensaje legible de un error de la API (los 422 de Pydantic traen una lista). */
function mensajeDeApi(e: ApiError): string {
  const detail = (e.body as { detail?: unknown } | undefined)?.detail;
  if (Array.isArray(detail)) {
    const mensajes = detail
      .map((d) => (typeof d === "object" && d && "msg" in d ? String(d.msg) : ""))
      .map((m) => m.replace(/^Value error,\s*/i, ""))
      .filter(Boolean);
    if (mensajes.length > 0) return mensajes.join(" ");
  }
  if (typeof detail === "string" && detail) return detail;
  return "No se pudo cambiar la contraseña. Intente de nuevo.";
}

/**
 * RF-02: cambio de contraseña obligatorio. Valida la política en el servidor
 * de Next (la API vuelve a validarla) y, si la API lo acepta, el indicador
 * `debe_cambiar_password` queda apagado y se entra al sistema.
 */
export async function completarCambioObligatorio(
  _prev: EstadoCambioClave,
  fd: FormData,
): Promise<EstadoCambioClave> {
  const actual = String(fd.get("password_actual") ?? "");
  const nueva = String(fd.get("password_nuevo") ?? "");
  const confirmacion = String(fd.get("password_confirm") ?? "");

  if (!actual || !nueva || !confirmacion) {
    return { error: "Complete los tres campos." };
  }
  if (nueva !== confirmacion) {
    return { error: "La contraseña nueva y su confirmación no coinciden." };
  }
  if (nueva === actual) {
    return { error: "La contraseña nueva debe ser distinta a la actual." };
  }
  const incumplimiento = validarPoliticaPassword(nueva);
  if (incumplimiento) return { error: incumplimiento };

  if (isDemoMode()) redirect("/dashboard");

  const token = await getAccessToken();
  if (!token) redirect("/login");

  try {
    await api.post(
      "/auth/change-password",
      { password_actual: actual, password_nuevo: nueva },
      token,
    );
  } catch (e: unknown) {
    if (e instanceof ApiError) {
      if (e.status === 401) {
        // Sesión vencida o cuenta bloqueada/inactiva: hay que volver a entrar.
        await clearSession();
        redirect("/login");
      }
      return { error: mensajeDeApi(e) };
    }
    return { error: "No se pudo conectar con el servidor. Intente de nuevo." };
  }
  redirect("/dashboard");
}
