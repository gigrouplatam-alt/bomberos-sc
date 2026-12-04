"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { reingresar } from "./actions";
import {
  BaseFormProps,
  Field,
  ErrorBanner,
  FormActions,
  WarningBanner,
  inputClass,
} from "./_form-shared";

const TIPOS = [
  { value: "REINGRESO", label: "Reingreso" },
  { value: "REINCORPORACION", label: "Reincorporación" },
];

interface Props extends BaseFormProps {
  estatusActual: string;
}

export default function FormReingresar({
  funcionarioId,
  onSuccess,
  onCancel,
  estatusActual,
}: Props) {
  const router = useRouter();
  const [fecha, setFecha] = useState("");
  const [tipo, setTipo] = useState("REINGRESO");
  const [motivo, setMotivo] = useState("");
  const [resolucion, setResolucion] = useState("");
  const [baseLegal, setBaseLegal] = useState("");
  const [obs, setObs] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (!fecha) {
      setError("La fecha de reingreso es obligatoria");
      return;
    }
    start(async () => {
      const r = await reingresar(funcionarioId, {
        fecha_ingreso: fecha,
        tipo_ingreso: tipo,
        motivo,
        resolucion,
        base_legal: baseLegal,
        observaciones: obs,
      });
      if (r.ok) {
        onSuccess();
        router.refresh();
      } else {
        setError(r.error);
      }
    });
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <ErrorBanner message={error} />

      <WarningBanner>
        Se abre un <strong>nuevo período de servicio</strong> y el funcionario
        pasa de <strong>{estatusActual}</strong> a <strong>ACTIVO</strong>. La
        fecha de primer ingreso se conserva y los períodos anteriores no cambian.
      </WarningBanner>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field label="Fecha de reingreso" required hint="No puede ser anterior al último egreso.">
          <input
            type="date"
            value={fecha}
            onChange={(e) => setFecha(e.target.value)}
            className={inputClass}
            required
          />
        </Field>
        <Field label="Tipo" required>
          <select
            value={tipo}
            onChange={(e) => setTipo(e.target.value)}
            className={inputClass}
            required
          >
            {TIPOS.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <Field label="Motivo">
        <input
          type="text"
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
          className={inputClass}
          placeholder="Ej. Reingreso por concurso"
        />
      </Field>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field label="Resolución">
          <input
            type="text"
            value={resolucion}
            onChange={(e) => setResolucion(e.target.value)}
            className={`${inputClass} font-mono`}
          />
        </Field>
        <Field label="Base legal">
          <input
            type="text"
            value={baseLegal}
            onChange={(e) => setBaseLegal(e.target.value)}
            className={inputClass}
          />
        </Field>
      </div>

      <Field label="Observaciones">
        <textarea
          value={obs}
          onChange={(e) => setObs(e.target.value)}
          rows={3}
          className={`${inputClass} resize-y`}
        />
      </Field>

      <FormActions onCancel={onCancel} pending={pending} submitLabel="Registrar reingreso" />
    </form>
  );
}
