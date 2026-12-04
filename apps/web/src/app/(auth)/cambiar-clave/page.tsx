import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { KeyRound } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { requireAuth } from "@/lib/session";
import LogoutButton from "@/components/layout/LogoutButton";
import CambiarClaveForm from "./form";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Cambio de contraseña · Bomberos Caracas",
};

interface Me {
  usuario: string;
  nombre_completo: string;
  debe_cambiar_password: boolean;
}

/**
 * RF-02 — Cambio de contraseña obligatorio.
 *
 * Fuera del grupo (app) a propósito: no muestra la navegación del sistema.
 * Mientras el cambio esté pendiente, el layout de (app) redirige aquí y la API
 * rechaza con 403 todo lo que no sea /auth/me, /auth/change-password,
 * /auth/refresh y /auth/logout.
 */
export default async function CambiarClavePage() {
  const token = await requireAuth();

  let me: Me | null = null;
  let sesionInvalida = false;
  try {
    me = await api.get<Me>("/auth/me", token);
  } catch (e: unknown) {
    sesionInvalida = e instanceof ApiError && e.status === 401;
  }
  if (sesionInvalida) redirect("/login");
  if (me && !me.debe_cambiar_password) redirect("/dashboard");

  return (
    <div className="min-h-[100dvh] flex items-center justify-center bg-background p-6">
      <main className="w-full max-w-md" aria-labelledby="titulo-cambio-clave">
        <div className="flex items-center gap-3 mb-8">
          <div className="w-9 h-9 bg-primary rounded flex items-center justify-center">
            <span className="text-primary-foreground text-xs font-bold tracking-wide">CB</span>
          </div>
          <div>
            <div className="text-foreground text-sm font-semibold">Bomberos Caracas</div>
            <div className="text-muted-foreground text-xs">Cuerpo del Distrito Capital</div>
          </div>
        </div>

        <div className="bg-card rounded p-8 border border-border">
          <div className="mb-6 flex items-start gap-3">
            <KeyRound className="w-5 h-5 text-primary shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <h1 id="titulo-cambio-clave" className="text-lg font-semibold text-foreground">
                Cambie su contraseña
              </h1>
              <p className="text-sm text-muted-foreground mt-0.5">
                {me ? (
                  <>
                    La cuenta <span className="font-mono">@{me.usuario}</span> tiene una
                    contraseña inicial o restablecida. Para usar el sistema debe definir
                    una contraseña personal.
                  </>
                ) : (
                  "Para usar el sistema debe definir una contraseña personal."
                )}
              </p>
            </div>
          </div>

          {me ? (
            <CambiarClaveForm />
          ) : (
            <div
              role="alert"
              className="px-4 py-3 rounded border border-destructive/30 bg-destructive/10 text-destructive text-sm"
            >
              No se pudo verificar la cuenta con el servidor. Recargue la página o
              cierre la sesión e intente de nuevo.
            </div>
          )}

          <div className="mt-6 pt-4 border-t border-border">
            <LogoutButton />
          </div>
        </div>

        <p className="mt-4 text-center text-xs text-muted-foreground/70">
          Acceso restringido · Sesiones auditadas
        </p>
      </main>
    </div>
  );
}
