/**
 * Formata um nome completo para Title Case.
 * Exemplo: "MARCIO DA SILVA EDUARDO" -> "Marcio da Silva Eduardo"
 */
export const toTitleCase = (text: string | null | undefined): string => {
  if (!text) return '';

  // Lista de preposições que devem ficar em minúsculo após a primeira palavra
  const prepositions = ['da', 'de', 'do', 'das', 'dos', 'e'];

  return text
    .trim()
    .replace(/\s+/g, ' ')
    .toLowerCase()
    .split(' ')
    .filter(Boolean)
    .map((word, index) => {
      if (prepositions.includes(word) && index > 0) {
        return word;
      }

      return word.charAt(0).toUpperCase() + word.slice(1);
    })
    .join(' ');
};

/**
 * Extrai apenas o primeiro nome formatado em Title Case.
 * Exemplo: "JOYCE GOMES RODRIGUES" -> "Joyce"
 */
export const getPrimeiroNome = (text: string | null | undefined): string => {
  if (!text || !text.trim()) return '-';
  const primeiro = text.trim().split(/\s+/)[0];
  return toTitleCase(primeiro);
};

/**
 * Formata a localidade/base operacional para o padrão: "Cidade - UF".
 * Remove duplicatas (ex: "RIO DE JANEIRO/RJ,RIO DE JANEIRO/RJ" -> "Rio de Janeiro - RJ")
 * e formata a cidade em Title Case e a UF em maiúsculo.
 */
export const formatLocalEquipe = (base: string | null | undefined): string => {
  if (!base || !base.trim()) return '';

  // Divide por vírgulas para tratar múltiplas bases
  const parts = base.split(',').map(p => p.trim()).filter(Boolean);
  if (parts.length === 0) return '';

  // Remove duplicidades insensíveis a maiúsculas/minúsculas
  const uniqueParts: string[] = [];
  const seen = new Set<string>();

  for (const part of parts) {
    const normalized = part.toUpperCase().replace(/\s+/g, ' ');
    if (!seen.has(normalized)) {
      seen.add(normalized);
      uniqueParts.push(part);
    }
  }

  const formattedParts = uniqueParts.map(part => {
    // Formato com barra: "CIDADE/UF" (ex: "RIO DE JANEIRO/RJ")
    if (part.includes('/')) {
      const [cidade, uf] = part.split('/');
      const cidadeFormatada = toTitleCase(cidade.trim());
      const ufFormatada = (uf || '').trim().toUpperCase();
      return ufFormatada ? `${cidadeFormatada} - ${ufFormatada}` : cidadeFormatada;
    }

    // Formato com hífen: "CIDADE - UF" (ex: "RIO DE JANEIRO - RJ")
    if (part.includes(' - ') || part.includes('-')) {
      const [cidade, uf] = part.includes(' - ') ? part.split(' - ') : part.split('-');
      const cidadeFormatada = toTitleCase(cidade.trim());
      const ufFormatada = (uf || '').trim().toUpperCase();
      return ufFormatada ? `${cidadeFormatada} - ${ufFormatada}` : cidadeFormatada;
    }

    // Texto livre (ex: "Base Central")
    return toTitleCase(part);
  });

  return formattedParts.join(', ');
};

