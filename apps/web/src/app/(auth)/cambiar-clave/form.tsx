"use client";

import { useState } from "react";
import { useFormState, useFormStatus } from "react-dom";
import { Check, Circle } from "lucide-react";
import { REGLAS_PASSWORD } from "@/lib/politica-password";
import { completarCambioObligatorio, type EstadoCambioClave } from "./actions";

const inicial: EstadoCambioClave = {};

function BotonGuardar() {
  const { pending } = useFormStatus();
  return (
    <button
      type="submit"
      disabled={pending}
      aria-disabled={pending}
      className="btn-primary w-full py-2.5 font-semibold"
    >
      {pending ? "Guardando…" : "Cambiar contraseña y continuar"}
    </button>
  );
}

export default function CambiarClaveForm() {
  const [estado, accion] = useFormState(completarCambioObligatorio, inicial);
  const [nueva, setNueva] = useState("");
  const [confirmacion, setConfirmacion] = useState("");

  const cumplidas = REGLAS_PASSWORD.filter((r) => r.cumple(nueva)).length;
  const coinciden = confirmacion.length > 0 && confirmacion === nueva;

  return (
    <form action={accion} className="space-y-4" noValidate>
      {estado.error && (
        <div
          role="alert"
          className="px-4 py-3 rounded border border-destructive/30 bg-destructive/10 text-destructive text-sm"
        >
          {estado.error}
        </div>
      )}

      <div>
        <label
          htmlFor="password_actual"
          className="block text-xs font-semibold text-foreground mb-1.5 uppercase tracking-wide"
        >
          Contraseña actual
        </label>
        <input
          id="password_actual"
          name="password_actual"
          type="password"
          autoComplete="current-password"
          required
          aria-required="true"
          autoFocus
          className="input"
        />
      </div>

      <div>
        <label
          htmlFor="password_nuevo"
          className="block text-xs font-semibold text-foreground mb-1.5 uppercase tracking-wide"
        >
          Contraseña nueva
        </label>
        <input
          id="password_nuevo"
          name="password_nuevo"
          type="password"
          autoComplete="new-password"
          required
          aria-required="true"
          aria-describedby="reglas-password"
          value={nueva}
          onChange={(e) => setNueva(e.target.value)}
          className="input"
        />
        <div id="reglas-password" className="mt-2">
          <p className="text-[11px] text-muted-foreground mb-1">
            Debe contener:
            <span className="sr-only" aria-live="polite">
              {` ${cumplidas} de ${REGLAS_PASSWORD.length} requisitos cumplidos.`}
            </span>
          </p>
          <ul className="space-y-0.5">
            {REGLAS_PASSWORD.map((r) => {
              const ok = r.cumple(nueva);
              return (
                <li
                  key={r.id}
                  className={`flex items-center gap-1.5 text-[12px] ${
                    ok ? "text-emerald-700 dark:text-emerald-400" : "text-muted-foreground"
                  }`}
                >
                  {ok ? (
                    <Check className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  ) : (
                    <Circle className="w-3 h-3 shrink-0" aria-hidden="true" />
                  )}
                  <span>{r.texto}</span>
                  <span className="sr-only">{ok ? "(cumplido)" : "(pendiente)"}</span>
                </li>
              );
            })}
          </ul>
        </div>
      </div>

      <div>
        <label
          htmlFor="password_confirm"
          className="block text-xs font-semibold text-foreground mb-1.5 uppercase tracking-wide"
        >
          Confirmar contraseña nueva
        </label>
        <input
          id="password_confirm"
          name="password_confirm"
          type="password"
          autoComplete="new-password"
          required
          aria-required="true"
          aria-invalid={confirmacion.length > 0 && !coinciden}
          aria-describedby="confirmacion-estado"
          value={confirmacion}
          onChange={(e) => setConfirmacion(e.target.value)}
          className="input"
        />
        <p id="confirmacion-estado" aria-live="polite" className="mt-1 text-[12px] min-h-[1rem]">
          {confirmacion.length > 0 &&
            (coinciden ? (
              <span className="text-emerald-700 dark:text-emerald-400">Las contraseñas coinciden.</span>
            ) : (
              <span className="text-destructive">Las contraseñas no coinciden.</span>
            ))}
        </p>
      </div>

      <div className="pt-1">
        <BotonGuardar />
      </div>
    </form>
  );
}
