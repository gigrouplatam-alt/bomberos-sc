/**
 * Política de contraseñas vigente (la misma que valida la API en
 * POST /auth/change-password): 10 o más caracteres, con mayúscula,
 * minúscula, dígito y carácter especial.
 */

export interface ReglaPassword {
  id: string;
  texto: string;
  cumple: (clave: string) => boolean;
}

export const LONGITUD_MINIMA_PASSWORD = 10;

export const REGLAS_PASSWORD: ReglaPassword[] = [
  {
    id: "longitud",
    texto: `Al menos ${LONGITUD_MINIMA_PASSWORD} caracteres`,
    cumple: (c) => c.length >= LONGITUD_MINIMA_PASSWORD,
  },
  { id: "mayuscula", texto: "Una letra mayúscula", cumple: (c) => /[A-Z]/.test(c) },
  { id: "minuscula", texto: "Una letra minúscula", cumple: (c) => /[a-z]/.test(c) },
  { id: "digito", texto: "Un dígito", cumple: (c) => /\d/.test(c) },
  {
    id: "especial",
    texto: "Un carácter especial (por ejemplo # $ ! *)",
    cumple: (c) => /[^A-Za-z0-9]/.test(c),
  },
];

/** Devuelve el primer incumplimiento en una frase completa, o null si cumple. */
export function validarPoliticaPassword(clave: string): string | null {
  if (clave.length < LONGITUD_MINIMA_PASSWORD) {
    return `La contraseña debe tener al menos ${LONGITUD_MINIMA_PASSWORD} caracteres.`;
  }
  if (clave.length > 128) return "La contraseña no puede superar 128 caracteres.";
  if (!/[A-Z]/.test(clave)) return "La contraseña debe incluir al menos una mayúscula.";
  if (!/[a-z]/.test(clave)) return "La contraseña debe incluir al menos una minúscula.";
  if (!/\d/.test(clave)) return "La contraseña debe incluir al menos un dígito.";
  if (!/[^A-Za-z0-9]/.test(clave)) {
    return "La contraseña debe incluir al menos un carácter especial.";
  }
  return null;
}
