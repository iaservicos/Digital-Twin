import { create } from 'zustand';
import { api } from '../services/api';

export interface AlertaItem {
  id_alerta: number;
  remetente_matricula: string;
  remetente_nome: string;
  remetente_role: string;
  titulo: string;
  mensagem: string;
  categoria: 'COMUNICADO' | 'OPERACIONAL' | 'URGENTE' | 'PREMIACAO';
  publico_alvo: string;
  alvo_id?: string | null;
  criado_em: string;
  expira_em?: string | null;
  lido: boolean;
  lido_em?: string | null;
}

export interface TicketSuporteItem {
  id_ticket: number;
  autor_matricula: string;
  autor_nome: string;
  autor_role: string;
  destinatario_tipo: 'SUPERVISOR' | 'MODERADOR';
  destinatario_id?: string | null;
  assunto: string;
  categoria: 'DUVIDA_PONTUACAO' | 'CONTESTACAO' | 'SISTEMA' | 'OUTROS';
  mensagem: string;
  resposta?: string | null;
  respondido_por?: string | null;
  respondido_em?: string | null;
  status: 'ABERTO' | 'EM_ANDAMENTO' | 'RESPONDIDO' | 'RESOLVIDO';
  criado_em: string;
}

interface AlertState {
  alertas: AlertaItem[];
  tickets: TicketSuporteItem[];
  totalNaoLidos: number;
  isLoading: boolean;
  isDrawerOpen: boolean;
  isNovoAlertaOpen: boolean;
  isHelpCenterOpen: boolean;
  helpCenterActiveTab: 'regras' | 'elegibilidade' | 'faq' | 'contato' | 'tour';
  
  // Tour Guiado State
  isTourActive: boolean;
  tourStep: number;

  // Actions de Alertas
  openDrawer: () => void;
  closeDrawer: () => void;
  openNovoAlertaModal: () => void;
  closeNovoAlertaModal: () => void;
  fetchAlertas: () => Promise<void>;
  marcarComoLido: (idAlerta: number) => Promise<void>;
  marcarTodosComoLidos: () => Promise<void>;
  criarAlerta: (dados: {
    titulo: string;
    mensagem: string;
    categoria?: string;
    publico_alvo: string;
    alvo_id?: string | null;
  }) => Promise<boolean>;

  // Actions de Canal de Atendimento (Tickets)
  fetchTickets: () => Promise<void>;
  criarTicket: (dados: {
    destinatario_tipo: string;
    destinatario_id?: string | null;
    assunto: string;
    categoria: string;
    mensagem: string;
  }) => Promise<boolean>;
  responderTicket: (idTicket: number, resposta: string, novoStatus?: string) => Promise<boolean>;

  // Actions de Centro de Ajuda
  openHelpCenter: (tab?: 'regras' | 'elegibilidade' | 'faq' | 'contato' | 'tour') => void;
  closeHelpCenter: () => void;
  setHelpCenterTab: (tab: 'regras' | 'elegibilidade' | 'faq' | 'contato' | 'tour') => void;

  // Actions do Tour
  startTour: () => void;
  nextTourStep: () => void;
  prevTourStep: () => void;
  endTour: () => void;
}

export const useAlertStore = create<AlertState>((set, get) => ({
  alertas: [],
  tickets: [],
  totalNaoLidos: 0,
  isLoading: false,
  isDrawerOpen: false,
  isNovoAlertaOpen: false,
  isHelpCenterOpen: false,
  helpCenterActiveTab: 'regras',

  isTourActive: false,
  tourStep: 1,

  openDrawer: () => {
    set({ isDrawerOpen: true });
    get().fetchAlertas();
  },
  closeDrawer: () => set({ isDrawerOpen: false }),

  openNovoAlertaModal: () => set({ isNovoAlertaOpen: true }),
  closeNovoAlertaModal: () => set({ isNovoAlertaOpen: false }),

  fetchAlertas: async () => {
    try {
      set({ isLoading: true });
      const response = await api.get('/alertas');
      const data = response.data || {};
      set({
        alertas: data.alertas || [],
        totalNaoLidos: data.total_nao_lidos || 0,
        isLoading: false
      });
    } catch (err) {
      console.warn('Erro ao carregar alertas:', err);
      set({ isLoading: false });
    }
  },

  marcarComoLido: async (idAlerta: number) => {
    try {
      // Atualização otimista
      set((state) => ({
        alertas: state.alertas.map((a) =>
          a.id_alerta === idAlerta ? { ...a, lido: true } : a
        ),
        totalNaoLidos: Math.max(0, state.totalNaoLidos - 1)
      }));
      await api.post(`/alertas/${idAlerta}/lido`);
    } catch (err) {
      console.error('Erro ao marcar alerta como lido:', err);
    }
  },

  marcarTodosComoLidos: async () => {
    try {
      set((state) => ({
        alertas: state.alertas.map((a) => ({ ...a, lido: true })),
        totalNaoLidos: 0
      }));
      await api.post('/alertas/marcar-todos-lidos');
    } catch (err) {
      console.error('Erro ao marcar todos os alertas como lidos:', err);
    }
  },

  criarAlerta: async (dados) => {
    try {
      await api.post('/alertas', dados);
      await get().fetchAlertas();
      set({ isNovoAlertaOpen: false });
      return true;
    } catch (err) {
      console.error('Erro ao criar alerta:', err);
      return false;
    }
  },

  fetchTickets: async () => {
    try {
      const response = await api.get('/comunicacao/tickets');
      const data = response.data || {};
      set({ tickets: data.tickets || [] });
    } catch (err) {
      console.warn('Erro ao carregar tickets:', err);
    }
  },

  criarTicket: async (dados) => {
    try {
      await api.post('/comunicacao/tickets', dados);
      await get().fetchTickets();
      return true;
    } catch (err) {
      console.error('Erro ao abrir solicitação:', err);
      return false;
    }
  },

  responderTicket: async (idTicket, resposta, novoStatus = 'RESPONDIDO') => {
    try {
      await api.post(`/comunicacao/tickets/${idTicket}/responder`, {
        resposta,
        novo_status: novoStatus
      });
      await get().fetchTickets();
      return true;
    } catch (err) {
      console.error('Erro ao responder solicitação:', err);
      return false;
    }
  },

  openHelpCenter: (tab = 'regras') => set({ isHelpCenterOpen: true, helpCenterActiveTab: tab }),
  closeHelpCenter: () => set({ isHelpCenterOpen: false }),
  setHelpCenterTab: (tab) => set({ helpCenterActiveTab: tab }),

  startTour: () => {
    set({ isTourActive: true, tourStep: 1, isHelpCenterOpen: false, isDrawerOpen: false });
    try {
      localStorage.setItem('brilhamais_tour_completed', 'true');
    } catch (e) {
      // Ignora erro de storage
    }
  },
  nextTourStep: () => {
    const current = get().tourStep;
    if (current >= 5) {
      set({ isTourActive: false, tourStep: 1 });
    } else {
      set({ tourStep: current + 1 });
    }
  },
  prevTourStep: () => {
    const current = get().tourStep;
    if (current > 1) {
      set({ tourStep: current - 1 });
    }
  },
  endTour: () => set({ isTourActive: false, tourStep: 1 })
}));

