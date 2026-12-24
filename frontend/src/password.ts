export const MIN_PASSWORD = 12;
export const MAX_PASSWORD = 128;

// Sem caracteres que se confundem ao ditar ou copiar à mão (0/o, 1/l/i).
const ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789";

/** Gera uma senha provisória de cerca de 79 bits, como "k7mp-x2ch-9wqd-t4ra". */
export function generatePassword(): string {
  const characters: string[] = [];
  // Descarta valores acima do maior múltiplo, para não favorecer letras.
  const limit = 256 - (256 % ALPHABET.length);
  while (characters.length < 16) {
    const [byte = 255] = crypto.getRandomValues(new Uint8Array(1));
    if (byte < limit) characters.push(ALPHABET.charAt(byte % ALPHABET.length));
  }
  return characters.join("").replace(/(.{4})(?=.)/g, "$1-");
}
