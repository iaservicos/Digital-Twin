import React, { useState, useEffect } from 'react';
import { 
  X, 
  HelpCircle, 
  BookOpen, 
  Award, 
  MessageSquare, 
  Compass, 
  Search, 
  Send, 
  CheckCircle2, 
  Clock, 
  UserCheck, 
  ShieldCheck,
  ChevronRight,
  Loader2
} from 'lucide-react';
import { useAlertStore } from '../../store/alertStore';
import { useAuthStore } from '../../store/authStore';

export const HelpCenterModal: React.FC = () => {
  const { 
    isHelpCenterOpen, 
    closeHelpCenter, 
    helpCenterActiveTab, 
    setHelpCenterTab,
    tickets,
    fetchTickets,
    criarTicket,
    responderTicket,
    startTour
  } = useAlertStore();

  const { user } = useAuthStore();
  const userRole = (user?.role || 'PADRAO').toUpperCase();
  const isGestorOuModerador = userRole === 'ADMINISTRADOR' || userRole === 'MODERADOR' || userRole === 'ROLE_MODERADOR';

  // State para envio de nova dúvida
  const [destinatarioTipo, setDestinatarioTipo] = useState<'SUPERVISOR' | 'MODERADOR'>('SUPERVISOR');
  const [assunto, setAssunto] = useState('');
  const [categoria, setCategoria] = useState('DUVIDA_PONTUACAO');
  const [mensagem, setMensagem] = useState('');
  const [submittingTicket, setSubmittingTicket] = useState(false);
  const [ticketSuccess, setTicketSuccess] = useState(false);

  // State para resposta de gestor
  const [ticketSelecionado, setTicketSelecionado] = useState<number | null>(null);
  const [respostaTexto, setRespostaTexto] = useState('');
  const [submittingResposta, setSubmittingResposta] = useState(false);

  // Busca no FAQ
  const [faqSearch, setFaqSearch] = useState('');

  useEffect(() => {
    if (isHelpCenterOpen) {
      fetchTickets();
    }
  }, [isHelpCenterOpen, fetchTickets]);

  if (!isHelpCenterOpen) return null;

  const handleCriarTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assunto.trim() || !mensagem.trim()) return;

    setSubmittingTicket(true);
    const ok = await criarTicket({
      destinatario_tipo: destinatarioTipo,
      assunto: assunto.trim(),
      categoria,
      mensagem: mensagem.trim()
    });

    setSubmittingTicket(false);
    if (ok) {
      setTicketSuccess(true);
      setTimeout(() => {
        setTicketSuccess(false);
        setAssunto('');
        setMensagem('');
      }, 1500);
    }
  };

  const handleResponderTicket = async (idTicket: number) => {
    if (!respostaTexto.trim()) return;
    setSubmittingResposta(true);
    await responderTicket(idTicket, respostaTexto.trim());
    setSubmittingResposta(false);
    setTicketSelecionado(null);
    setRespostaTexto('');
  };

  const faqs = [
    {
      p: 'Como é calculada a nota de elegibilidade da premiação?',
      r: 'Para estar Elegível à premiação da campanha, o técnico precisa alcançar a nota de corte de no mínimo 70,0 pontos no somatório total dos 6 KPIs oficiais, além de atingir o gatilho eliminatório de SLA da Operação (≥ 90.0%).'
    },
    {
      p: 'O que acontece se a taxa de SLA da Operação ficar abaixo de 90%?',
      r: 'O SLA de 90.0% é um gatilho eliminatório da operação. Caso a operação feche abaixo de 90.0%, os pontos desse indicador são zerados e o técnico fica temporariamente inelegível até a recuperação da meta.'
    },
    {
      p: 'Como funciona a regra de Reincidência de 30 dias?',
      r: 'Qualquer atendimento no mesmo cliente/equipamento realizado dentro de 30 dias após um reparo prévio é contabilizado como reincidente. A meta é manter a taxa em até 7,0% para obter a pontuação máxima.'
    },
    {
      p: 'O que são perdas de peças com retorno pós-72h?',
      r: 'Peças solicitadas para atendimento que não foram utilizadas e demoraram mais de 72 horas para serem devolvidas ao estoque contam no índice de perdas de peças da equipe e do técnico.'
    },
    {
      p: 'Como faço para contestar a pontuação de um chamado?',
      r: 'Acesse a aba "Canal de Atendimento" aqui no Centro de Ajuda, selecione a categoria "Contestação de Indicador" e informe o número do chamado. Seu supervisor analisará a solicitação diretamente.'
    }
  ];

  const faqsFiltradas = faqs.filter(
    f => f.p.toLowerCase().includes(faqSearch.toLowerCase()) || f.r.toLowerCase().includes(faqSearch.toLowerCase())
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-5 bg-black/75 backdrop-blur-sm animate-fade-in">
      <div 
        className="w-full max-w-4xl h-[90vh] max-h-[46rem] rounded-2xl bg-light-surface dark:bg-surface border border-light-border dark:border-border shadow-2xl overflow-hidden flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabeçalho */}
        <div className="px-5 py-4 border-b border-light-border dark:border-border flex items-center justify-between bg-light-surface-elevated/70 dark:bg-surface-elevated/70 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-primary/15 text-primary flex items-center justify-center">
              <HelpCircle size={20} />
            </div>
            <div>
              <h2 className="text-sm sm:text-base font-black text-light-text-main dark:text-text-main">
                Central de Ajuda, Regras e Atendimento
              </h2>
              <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                Tire dúvidas sobre pontuação, entenda as regras da campanha e converse com a supervisão.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={startTour}
              className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-primary/15 text-primary hover:bg-primary/25 border border-primary/30 font-bold text-xs transition-colors cursor-pointer"
            >
              <Compass size={14} />
              <span>Tour pelo Cockpit</span>
            </button>

            <button
              type="button"
              onClick={closeHelpCenter}
              className="w-8 h-8 rounded-full flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main hover:bg-light-surface dark:hover:bg-surface transition-colors cursor-pointer"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Barra de Navegação das Abas */}
        <div className="px-5 border-b border-light-border dark:border-border bg-light-surface dark:bg-surface flex items-center gap-2 overflow-x-auto shrink-0">
          <button
            type="button"
            onClick={() => setHelpCenterTab('regras')}
            className={`py-3 px-3 text-xs font-bold border-b-2 flex items-center gap-2 transition-all cursor-pointer whitespace-nowrap ${
              helpCenterActiveTab === 'regras'
                ? 'border-primary text-primary'
                : 'border-transparent text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
            }`}
          >
            <BookOpen size={14} />
            <span>Regulamento (100 Pts)</span>
          </button>

          <button
            type="button"
            onClick={() => setHelpCenterTab('elegibilidade')}
            className={`py-3 px-3 text-xs font-bold border-b-2 flex items-center gap-2 transition-all cursor-pointer whitespace-nowrap ${
              helpCenterActiveTab === 'elegibilidade'
                ? 'border-primary text-primary'
                : 'border-transparent text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
            }`}
          >
            <Award size={14} />
            <span>Critérios de Premiação (70 Pts)</span>
          </button>

          <button
            type="button"
            onClick={() => setHelpCenterTab('faq')}
            className={`py-3 px-3 text-xs font-bold border-b-2 flex items-center gap-2 transition-all cursor-pointer whitespace-nowrap ${
              helpCenterActiveTab === 'faq'
                ? 'border-primary text-primary'
                : 'border-transparent text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
            }`}
          >
            <Search size={14} />
            <span>Perguntas Frequentes (FAQ)</span>
          </button>

          <button
            type="button"
            onClick={() => setHelpCenterTab('contato')}
            className={`py-3 px-3 text-xs font-bold border-b-2 flex items-center gap-2 transition-all cursor-pointer whitespace-nowrap ${
              helpCenterActiveTab === 'contato'
                ? 'border-primary text-primary'
                : 'border-transparent text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
            }`}
          >
            <MessageSquare size={14} />
            <span>Canal de Atendimento ({tickets.length})</span>
          </button>
        </div>

        {/* Conteúdo Dinâmico por Aba */}
        <div className="flex-1 overflow-y-auto p-5">
          {/* ABA 1: REGULAMENTO DOS 100 PONTOS */}
          {helpCenterActiveTab === 'regras' && (
            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-primary/10 border border-primary/20">
                <h4 className="text-xs font-bold text-primary uppercase tracking-wide mb-1">
                  Distribuição Oficial dos 100 Pontos do Programa
                </h4>
                <p className="text-xs text-light-text-secondary dark:text-text-secondary">
                  A pontuação total é apurada em ciclos mensais a partir de 6 indicadores (KPIs), combinando desempenho individual e coletivo da equipe.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                {/* SLA Operação */}
                <div className="p-3.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-light-text-main dark:text-text-main">SLA da Operação</span>
                    <span className="font-black text-emerald-500">35,0 pts</span>
                  </div>
                  <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                    Gatilho eliminatório da operação. Meta: <strong>≥ 90.0%</strong>. Se atingir 100%, concede 35 pts; se entre 90% e 99%, concede 30 pts. Abaixo de 90%, zera.
                  </p>
                </div>

                {/* Reincidência Individual */}
                <div className="p-3.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-light-text-main dark:text-text-main">Reincidência Individual</span>
                    <span className="font-black text-primary">15,0 pts</span>
                  </div>
                  <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                    Taxa de atendimentos repetidos em até 30 dias feitos pelo próprio técnico. Meta: <strong>≤ 7.0%</strong> para pontuação integral.
                  </p>
                </div>

                {/* Reincidência da Equipe */}
                <div className="p-3.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-light-text-main dark:text-text-main">Reincidência da Equipe</span>
                    <span className="font-black text-cyan-500">15,0 pts</span>
                  </div>
                  <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                    Média de reincidência de toda a base operacional do técnico. Incentiva o apoio e a qualidade mútua entre os colegas.
                  </p>
                </div>

                {/* Perdas de Peças Individual */}
                <div className="p-3.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-light-text-main dark:text-text-main">Perdas de Peças (Individual)</span>
                    <span className="font-black text-primary">15,0 pts</span>
                  </div>
                  <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                    Peças não utilizadas e devolvidas com atraso superior a 72h. Meta: <strong>≤ 1.0%</strong> de perdas para 15 pts.
                  </p>
                </div>

                {/* Perdas de Peças Equipe */}
                <div className="p-3.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-light-text-main dark:text-text-main">Perdas de Peças (Equipe)</span>
                    <span className="font-black text-cyan-500">15,0 pts</span>
                  </div>
                  <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                    Desempenho logístico coletivo da base. Garantia de acurácia de estoque no território atendido.
                  </p>
                </div>

                {/* Consumo de Peças */}
                <div className="p-3.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-light-text-main dark:text-text-main">Consumo de Peças</span>
                    <span className="font-black text-amber-500">5,0 pts</span>
                  </div>
                  <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                    Proporção de chamados solucionados com troca de peças. Meta: <strong>≤ 25.0%</strong> de consumo para obter 5,0 pts integrais.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* ABA 2: ELEGIBILIDADE & PREMIAÇÃO */}
          {helpCenterActiveTab === 'elegibilidade' && (
            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-start gap-3">
                <ShieldCheck size={20} className="text-emerald-500 shrink-0 mt-0.5" />
                <div>
                  <h4 className="text-xs font-bold text-emerald-500 uppercase tracking-wide">
                    Como Ser Elegível à Premiação Financeira
                  </h4>
                  <p className="text-xs text-light-text-secondary dark:text-text-secondary mt-1">
                    A elegibilidade é a validação necessária para que o técnico tenha direito ao valor de premiação projetado da campanha.
                  </p>
                </div>
              </div>

              <div className="space-y-3">
                <div className="p-4 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border flex items-start gap-3">
                  <div className="w-6 h-6 rounded-full bg-primary/20 text-primary font-black text-xs flex items-center justify-center shrink-0">
                    1
                  </div>
                  <div>
                    <h5 className="text-xs font-bold text-light-text-main dark:text-text-main">
                      Nota de Corte: Mínimo de 70,0 Pontos
                    </h5>
                    <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-0.5">
                      O somatório final dos 6 KPIs deve atingir 70 pontos ou mais até o último dia do ciclo de apuração.
                    </p>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border flex items-start gap-3">
                  <div className="w-6 h-6 rounded-full bg-emerald-500/20 text-emerald-500 font-black text-xs flex items-center justify-center shrink-0">
                    2
                  </div>
                  <div>
                    <h5 className="text-xs font-bold text-light-text-main dark:text-text-main">
                      Gatilho de SLA: Taxa da Operação ≥ 90.0%
                    </h5>
                    <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-0.5">
                      Mesmo que a soma dos outros indicadores alcance 70 pontos, o SLA geral não pode estar abaixo de 90.0%.
                    </p>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border flex items-start gap-3">
                  <div className="w-6 h-6 rounded-full bg-cyan-500/20 text-cyan-500 font-black text-xs flex items-center justify-center shrink-0">
                    3
                  </div>
                  <div>
                    <h5 className="text-xs font-bold text-light-text-main dark:text-text-main">
                      Faixas de Premiação e Pagamento
                    </h5>
                    <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-0.5">
                      O valor do prêmio é proporcional à pontuação obtida (de R$ 100 a valores superiores para notas de excelência), creditado em folha no mês subsequente.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ABA 3: PERGUNTAS FREQUENTES (FAQ) */}
          {helpCenterActiveTab === 'faq' && (
            <div className="space-y-3">
              <div className="relative">
                <Search size={14} className="absolute left-3 top-3 text-light-text-muted dark:text-text-muted" />
                <input
                  type="text"
                  placeholder="Buscar dúvida ou palavra-chave (ex: reincidência, chamado, gatilho)..."
                  value={faqSearch}
                  onChange={(e) => setFaqSearch(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 text-xs rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border text-light-text-main dark:text-text-main focus:border-primary outline-none"
                />
              </div>

              <div className="space-y-2 mt-3">
                {faqsFiltradas.length === 0 ? (
                  <p className="text-center text-xs text-light-text-muted dark:text-text-muted py-6">
                    Nenhuma resposta encontrada para esta busca. Envie sua dúvida no Canal de Atendimento.
                  </p>
                ) : (
                  faqsFiltradas.map((faq, idx) => (
                    <div key={idx} className="p-3.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-1">
                      <h5 className="text-xs font-bold text-light-text-main dark:text-text-main flex items-center gap-1.5">
                        <span className="text-primary font-black">Q:</span> {faq.p}
                      </h5>
                      <p className="text-[11px] text-light-text-secondary dark:text-text-secondary pl-4 leading-relaxed">
                        {faq.r}
                      </p>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {/* ABA 4: CANAL DE ATENDIMENTO BIDIRECIONAL */}
          {helpCenterActiveTab === 'contato' && (
            <div className="space-y-5">
              {/* Formulário para abrir nova dúvida */}
              <div className="p-4 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold text-light-text-main dark:text-text-main flex items-center gap-1.5">
                    <Send size={13} className="text-primary" />
                    Enviar Solicitação / Dúvida
                  </h4>
                  <span className="text-[10px] text-light-text-muted dark:text-text-muted">
                    Respondido por seu Supervisor ou Moderador do Sistema
                  </span>
                </div>

                {ticketSuccess ? (
                  <div className="py-4 flex items-center justify-center gap-2 text-emerald-500 text-xs font-bold">
                    <CheckCircle2 size={16} />
                    <span>Sua solicitação foi enviada! O gestor receberá no painel de atendimento.</span>
                  </div>
                ) : (
                  <form onSubmit={handleCriarTicket} className="space-y-2.5">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                      <div>
                        <label className="text-[10px] font-bold text-light-text-muted dark:text-text-muted block mb-1">
                          Direcionar Para
                        </label>
                        <select
                          value={destinatarioTipo}
                          onChange={(e) => setDestinatarioTipo(e.target.value as any)}
                          className="w-full px-2.5 py-1.5 rounded-lg bg-light-surface dark:bg-surface border border-light-border dark:border-border text-xs font-semibold text-light-text-main dark:text-text-main focus:border-primary outline-none cursor-pointer"
                        >
                          <option value="SUPERVISOR">👔 Meu Supervisor de Campo</option>
                          <option value="MODERADOR">🛡️ Suporte Técnico do Sistema</option>
                        </select>
                      </div>

                      <div>
                        <label className="text-[10px] font-bold text-light-text-muted dark:text-text-muted block mb-1">
                          Categoria do Assunto
                        </label>
                        <select
                          value={categoria}
                          onChange={(e) => setCategoria(e.target.value)}
                          className="w-full px-2.5 py-1.5 rounded-lg bg-light-surface dark:bg-surface border border-light-border dark:border-border text-xs font-semibold text-light-text-main dark:text-text-main focus:border-primary outline-none cursor-pointer"
                        >
                          <option value="DUVIDA_PONTUACAO">Dúvida sobre Pontuação / Metas</option>
                          <option value="CONTESTACAO">Contestação de Chamado / SLA</option>
                          <option value="SISTEMA">Problema no Sistema / Bug</option>
                          <option value="OUTROS">Outros Assuntos</option>
                        </select>
                      </div>
                    </div>

                    <div>
                      <input
                        type="text"
                        required
                        placeholder="Título resumido da solicitação (ex: Chamado 40599 não pontuado)"
                        value={assunto}
                        onChange={(e) => setAssunto(e.target.value)}
                        className="w-full px-3 py-1.5 rounded-lg bg-light-surface dark:bg-surface border border-light-border dark:border-border text-xs font-semibold text-light-text-main dark:text-text-main focus:border-primary outline-none"
                      />
                    </div>

                    <div>
                      <textarea
                        rows={3}
                        required
                        placeholder="Descreva detalhadamente sua dúvida ou contestação..."
                        value={mensagem}
                        onChange={(e) => setMensagem(e.target.value)}
                        className="w-full px-3 py-1.5 rounded-lg bg-light-surface dark:bg-surface border border-light-border dark:border-border text-xs font-medium text-light-text-main dark:text-text-main focus:border-primary outline-none resize-none"
                      />
                    </div>

                    <div className="flex justify-end">
                      <button
                        type="submit"
                        disabled={submittingTicket}
                        className="px-4 py-1.5 rounded-xl text-xs font-bold bg-primary text-background hover:opacity-90 flex items-center gap-1.5 transition-all cursor-pointer disabled:opacity-50"
                      >
                        {submittingTicket ? <Loader2 size={13} className="animate-spin" /> : <Send size={13} />}
                        <span>Enviar Solicitação</span>
                      </button>
                    </div>
                  </form>
                )}
              </div>

              {/* Histórico de Solicitações */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold text-light-text-main dark:text-text-main">
                  Histórico de Solicitações & Respostas ({tickets.length})
                </h4>

                {tickets.length === 0 ? (
                  <p className="text-xs text-light-text-muted dark:text-text-muted text-center py-4">
                    Nenhuma solicitação aberta até o momento.
                  </p>
                ) : (
                  tickets.map((t) => (
                    <div key={t.id_ticket} className="p-3.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border space-y-2">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <div className="flex items-center gap-2">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            t.status === 'RESPONDIDO' || t.status === 'RESOLVIDO'
                              ? 'bg-emerald-500/15 text-emerald-500 border border-emerald-500/30'
                              : 'bg-amber-500/15 text-amber-500 border border-amber-500/30'
                          }`}>
                            {t.status}
                          </span>
                          <span className="text-xs font-bold text-light-text-main dark:text-text-main">
                            {t.assunto}
                          </span>
                        </div>
                        <span className="text-[10px] text-light-text-muted dark:text-text-muted flex items-center gap-1">
                          <Clock size={10} />
                          {new Date(t.criado_em).toLocaleDateString('pt-BR')}
                        </span>
                      </div>

                      <p className="text-[11px] text-light-text-secondary dark:text-text-secondary pl-2 border-l-2 border-primary/30">
                        {t.mensagem}
                      </p>

                      {/* Resposta recebida */}
                      {t.resposta ? (
                        <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-[11px] space-y-1">
                          <div className="flex items-center justify-between font-bold text-emerald-600 dark:text-emerald-400">
                            <span className="flex items-center gap-1">
                              <UserCheck size={12} /> Respondido por: {t.respondido_por}
                            </span>
                            <span className="text-[10px] opacity-75">
                              {t.respondido_em ? new Date(t.respondido_em).toLocaleDateString('pt-BR') : ''}
                            </span>
                          </div>
                          <p className="text-light-text-secondary dark:text-text-secondary">
                            {t.resposta}
                          </p>
                        </div>
                      ) : (
                        /* Formulário para gestor responder */
                        isGestorOuModerador && (
                          <div className="pt-2">
                            {ticketSelecionado === t.id_ticket ? (
                              <div className="space-y-2">
                                <textarea
                                  rows={2}
                                  placeholder="Escreva sua resposta oficial..."
                                  value={respostaTexto}
                                  onChange={(e) => setRespostaTexto(e.target.value)}
                                  className="w-full px-3 py-1.5 text-xs rounded-lg bg-light-surface dark:bg-surface border border-light-border dark:border-border text-light-text-main dark:text-text-main outline-none resize-none"
                                />
                                <div className="flex justify-end gap-2">
                                  <button
                                    type="button"
                                    onClick={() => setTicketSelecionado(null)}
                                    className="px-2.5 py-1 text-xs text-light-text-muted dark:text-text-muted hover:underline"
                                  >
                                    Cancelar
                                  </button>
                                  <button
                                    type="button"
                                    disabled={submittingResposta}
                                    onClick={() => handleResponderTicket(t.id_ticket)}
                                    className="px-3 py-1 rounded-lg text-xs font-bold bg-primary text-background hover:opacity-90 flex items-center gap-1"
                                  >
                                    {submittingResposta ? <Loader2 size={12} className="animate-spin" /> : <Send size={12} />}
                                    <span>Responder e Notificar</span>
                                  </button>
                                </div>
                              </div>
                            ) : (
                              <button
                                type="button"
                                onClick={() => setTicketSelecionado(t.id_ticket)}
                                className="text-[11px] font-bold text-primary hover:underline cursor-pointer flex items-center gap-1"
                              >
                                <span>Responder a este chamado</span>
                                <ChevronRight size={12} />
                              </button>
                            )}
                          </div>
                        )
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default HelpCenterModal;

