import React from 'react';
import { AlertTriangle, Building2, Radio, Sparkles } from 'lucide-react';
import type { AlertaItem } from '../../store/alertStore';

export const ALERTA_PRIORIDADE_CATEGORIA: Record<string, number> = {
  URGENTE: 0,
  OPERACIONAL: 1,
  PREMIACAO: 2,
  COMUNICADO: 3,
};

export function sortAlertasByPrioridade(alertas: AlertaItem[]): AlertaItem[] {
  return [...alertas].sort((a, b) => {
    const pa = ALERTA_PRIORIDADE_CATEGORIA[a.categoria] ?? 99;
    const pb = ALERTA_PRIORIDADE_CATEGORIA[b.categoria] ?? 99;
    if (pa !== pb) return pa - pb;
    return new Date(b.criado_em).getTime() - new Date(a.criado_em).getTime();
  });
}

export function getBadgeCategoria(categoria: string): React.ReactNode {
  switch (categoria) {
    case 'URGENTE':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/20 text-rose-600 dark:text-rose-300 border border-rose-500/35">
          <AlertTriangle size={11} /> Urgente
        </span>
      );
    case 'OPERACIONAL':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 border border-emerald-500/35">
          <Building2 size={11} /> Operacional
        </span>
      );
    case 'PREMIACAO':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/35">
          <Sparkles size={11} /> Premiação
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-sky-500/20 text-sky-700 dark:text-sky-300 border border-sky-500/35">
          <Radio size={11} /> Comunicado
        </span>
      );
  }
}

export function getUnreadAccentClass(categoria: string): string {
  switch (categoria) {
    case 'URGENTE':
      return 'border-l-rose-500';
    case 'OPERACIONAL':
      return 'border-l-emerald-500';
    case 'PREMIACAO':
      return 'border-l-amber-500';
    default:
      return 'border-l-primary';
  }
}

export function getTopBarAccentClass(categoria: string): string {
  switch (categoria) {
    case 'URGENTE':
      return 'bg-rose-500';
    case 'OPERACIONAL':
      return 'bg-emerald-500';
    case 'PREMIACAO':
      return 'bg-amber-500';
    default:
      return 'bg-primary';
  }
}

export function formatSenderRole(role?: string): string {
  const r = (role || '').toUpperCase();
  if (r === 'MODERADOR' || r === 'ROLE_MODERADOR') return 'Moderação';
  if (r === 'GERENTE' || r === 'ROLE_GERENTE') return 'Gerência';
  if (r === 'ADMINISTRADOR' || r === 'SUPERVISOR' || r === 'ADMIN') return 'Gestão';
  return role || 'Sistema';
}

export function formatAlertaDataHora(dataStr: string): string {
  try {
    const d = new Date(dataStr);
    return d.toLocaleDateString('pt-BR', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return dataStr;
  }
}
