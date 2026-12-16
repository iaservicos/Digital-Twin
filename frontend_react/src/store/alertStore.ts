import { create } from 'zustand';
import { api } from '../services/api';
import { sortAlertasByPrioridade } from '../components/alerts/alertFormatters';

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

export type HelpCenterTab = 'menu' | 'regras' | 'faq' | 'contato' | 'tour';
export type HelpRuleSlide = 0 | 1 | 2 | 3 | 4 | 5;

interface AlertState {
  alertas: AlertaItem[];
  tickets: TicketSuporteItem[];
  totalNaoLidos: number;
  isLoading: boolean;
  isDrawerOpen: boolean;
  isNovoAlertaOpen: boolean;
  isHelpCenterOpen: boolean;
  helpCenterActiveTab: HelpCenterTab;
  helpCenterRuleSlide: HelpRuleSlide;

  // Fila de Modal Automático de Não Lidas na Entrada
  isUnreadModalOpen: boolean;
  unreadQueue: AlertaItem[];
  unreadQueueIndex: number;
  hasAutoOpenedUnreadModal: boolean;
  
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
  openUnreadModalIfNeeded: () => void;
  closeUnreadModal: () => void;
  setUnreadQueueIndex: (index: number) => void;
  confirmarLeituraAtual: () => Promise<void>;
  resetAlertSession: () => void;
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
  openHelpCenter: (tab?: HelpCenterTab, ruleSlide?: HelpRuleSlide) => void;
  closeHelpCenter: () => void;
  setHelpCenterTab: (tab: HelpCenterTab) => void;
  setHelpCenterRuleSlide: (slide: HelpRuleSlide) => void;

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
  helpCenterActiveTab: 'menu',
  helpCenterRuleSlide: 0,

  isUnreadModalOpen: false,
  unreadQueue: [],
  unreadQueueIndex: 0,
  hasAutoOpenedUnreadModal: false,

  isTourActive: false,
  tourStep: 1,

  openDrawer: () => {
    set({ isDrawerOpen: true, isUnreadModalOpen: false });
    get().fetchAlertas();
  },
  closeDrawer: () => set({ isDrawerOpen: false }),

  openNovoAlertaModal: () => set({ isNovoAlertaOpen: true, isUnreadModalOpen: false }),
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
      get().openUnreadModalIfNeeded();
    } catch (err) {
      console.warn('Erro ao carregar alertas:', err);
      set({ isLoading: false });
    }
  },

  openUnreadModalIfNeeded: () => {
    const state = get();
    if (
      state.hasAutoOpenedUnreadModal ||
      state.isTourActive ||
      state.isHelpCenterOpen ||
      state.isNovoAlertaOpen ||
      state.isDrawerOpen
    ) {
      return;
    }
    const naoLidas = sortAlertasByPrioridade(state.alertas.filter((a) => !a.lido));
    if (naoLidas.length === 0) {
      set({ hasAutoOpenedUnreadModal: true });
      return;
    }
    set({
      unreadQueue: naoLidas,
      unreadQueueIndex: 0,
      isUnreadModalOpen: true,
      hasAutoOpenedUnreadModal: true,
    });
  },

  closeUnreadModal: () => set({ isUnreadModalOpen: false }),

  setUnreadQueueIndex: (index: number) => {
    const len = get().unreadQueue.length;
    if (len === 0) return;
    const clamped = Math.max(0, Math.min(index, len - 1));
    set({ unreadQueueIndex: clamped });
  },

  confirmarLeituraAtual: async () => {
    const { unreadQueue, unreadQueueIndex, marcarComoLido } = get();
    const current = unreadQueue[unreadQueueIndex];
    if (!current) {
      set({ isUnreadModalOpen: false, unreadQueue: [], unreadQueueIndex: 0 });
      return;
    }
    await marcarComoLido(current.id_alerta);
    const remaining = unreadQueue.filter((item) => item.id_alerta !== current.id_alerta);
    if (remaining.length === 0) {
      set({ unreadQueue: [], unreadQueueIndex: 0, isUnreadModalOpen: false });
      return;
    }
    set({
      unreadQueue: remaining,
      unreadQueueIndex: Math.min(unreadQueueIndex, remaining.length - 1),
    });
  },

  resetAlertSession: () =>
    set({
      alertas: [],
      tickets: [],
      totalNaoLidos: 0,
      isDrawerOpen: false,
      isNovoAlertaOpen: false,
      isUnreadModalOpen: false,
      unreadQueue: [],
      unreadQueueIndex: 0,
      hasAutoOpenedUnreadModal: false,
    }),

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
        totalNaoLidos: 0,
        isUnreadModalOpen: false,
        unreadQueue: [],
        unreadQueueIndex: 0,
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

  openHelpCenter: (tab = 'menu', ruleSlide = 0) =>
    set({ isHelpCenterOpen: true, helpCenterActiveTab: tab, helpCenterRuleSlide: ruleSlide }),
  closeHelpCenter: () => set({ isHelpCenterOpen: false }),
  setHelpCenterTab: (tab) => set({ helpCenterActiveTab: tab }),
  setHelpCenterRuleSlide: (slide) => set({ helpCenterRuleSlide: slide }),

  startTour: () => {
    set({
      isTourActive: true,
      tourStep: 1,
      isHelpCenterOpen: false,
      isDrawerOpen: false,
      isUnreadModalOpen: false,
    });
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

