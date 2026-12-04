"use server";

import { redirect } from "next/navigation";
import { api, RUTA_CAMBIO_CLAVE } from "@/lib/api";
import { setSessionCookies } from "@/lib/session";

export type LoginState = { error?: string };

export async function loginAction(_prev: LoginState, formData: FormData): Promise<LoginState> {
  const usuario = String(formData.get("usuario") || "").trim();
  const password = String(formData.get("password") || "");
  if (!usuario || !password) return { error: "Usuario y contraseña son obligatorios" };

  let debeCambiar = false;
  try {
    const res = await api.loginForm(usuario, password);
    await setSessionCookies(res.access_token, res.refresh_token, res.expires_in);
    debeCambiar = res.debe_cambiar_password === true;
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : "Error de autenticación";
    return { error: msg };
  }
  // RF-02: con el cambio pendiente la API rechaza todo lo demás; se lleva al
  // usuario directamente a la pantalla obligatoria de cambio de contraseña.
  redirect(debeCambiar ? RUTA_CAMBIO_CLAVE : "/dashboard");
}
