import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore, isSupervisorAdminUser } from '../store/authStore';
import { useSupervisorScopeStore } from '../store/supervisorScopeStore';
import { api } from '../services/api';
import { jwtDecode } from 'jwt-decode';
import { User, Lock, Eye, EyeOff } from 'lucide-react';
import MatrixBackground from '../components/common/MatrixBackground';
import { getBrilhaLogoFallbackSrc, getBrilhaLogoSrc, isChristmasSeason } from '../utils/brandLogo';

export default function LoginScreen() {
  const natalAtivo = isChristmasSeason();
  const navigate = useNavigate();
  const { token, user, setAuth } = useAuthStore();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  const redirecionarPorPerfil = (role?: string, cargo?: string) => {
    if (isSupervisorAdminUser({ matricula: '', role, cargo })) {
      navigate('/dashboard', { replace: true });
      return;
    }
    if (role === 'MODERADOR' || role === 'ADMINISTRADOR' || role === 'SUPERVISOR' || cargo === 'Administrador' || cargo === 'Super Administrador' || cargo === 'Supervisor de Campo') {
      navigate('/supervisao', { replace: true });
    } else {
      navigate('/dashboard', { replace: true });
    }
  };

  // Se o usuário já estiver com sessão ativa ao carregar a página de login
  useEffect(() => {
    if (token && user) {
      if (user.primeiroAcesso) {
        navigate('/onboarding', { replace: true });
      } else {
        redirecionarPorPerfil(user.role, user.cargo);
      }
    }
  }, [token, user]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    const form = e.target as HTMLFormElement;
    const userIdInput = (form.elements.namedItem('userId') as HTMLInputElement).value;
    const passwordInput = (form.elements.namedItem('password') as HTMLInputElement).value;

    try {
      const response = await api.post('/auth/login', {
        matricula: userIdInput,
        senha: passwordInput
      });

      const { accessToken, nome, cargo, localEquipe, role, primeiroAcesso, idSessao, idSupervisor } = response.data;
      const decoded: any = jwtDecode(accessToken);
      const nomeFinal = nome || decoded.nome || decoded.sub || userIdInput;

      useSupervisorScopeStore.getState().resetScope();

      // Autentica o usuário na store com idSessao para controle de acesso
      await setAuth(accessToken, {
        matricula: userIdInput,
        primeiroAcesso: Boolean(primeiroAcesso),
        nomeCompleto: nomeFinal,
        cargo: cargo,
        localEquipe: localEquipe,
        role: role,
        idSupervisor: idSupervisor ?? decoded.idSupervisor ?? undefined
      }, idSessao);

      setLoading(false);

      // Se for primeiro acesso, redireciona diretamente para a Tela de Boas-Vindas (Onboarding)
      if (primeiroAcesso) {
        navigate('/onboarding', { replace: true });
        return;
      }

      redirecionarPorPerfil(role, cargo);
    } catch (err: any) {
      setLoading(false);
      if (err.code === 'ECONNABORTED' || err.message?.includes('timeout')) {
        setError('O servidor está inicializando (Cold Start). Por favor, aguarde alguns segundos e clique em Entrar novamente.');
      } else if (err.response?.data?.detail) {
        setError(typeof err.response.data.detail === 'string' ? err.response.data.detail : JSON.stringify(err.response.data.detail));
      } else if (err.response?.status === 401) {
        setError('ID ou Senha inválidos. Verifique suas credenciais.');
      } else if (err.response?.status === 403) {
        setError('Acesso bloqueado (403). Acesse pelo endereço oficial (brilhamais.iaservicos.online) ou verifique se a rede/proxy está bloqueando a conexão.');
      } else if (err.response?.status && err.response.status >= 500) {
        setError('Erro interno no servidor (500). Por favor, tente novamente em alguns instantes.');
      } else if (!err.response) {
        setError('Falha de conexão com o servidor. Verifique sua rede e tente novamente.');
      } else {
        setError(err.response?.data?.message || 'Erro ao realizar login. Verifique suas credenciais.');
      }
      console.error('Erro de login:', err);
    }
  };

  return (
    <>
      {/* Plano de Fundo Procedural (Chuva Natalina em dezembro; Matrix Cyber nos demais meses) */}
      <MatrixBackground opacity={natalAtivo ? 0.45 : 0.2} fontSize={natalAtivo ? 14 : 10} />

      <div className="relative z-10 min-h-screen w-full flex flex-col md:flex-row items-center justify-center gap-8 md:gap-12 lg:gap-20 py-12 px-4 sm:px-6 lg:px-8">

        {/* Coluna Esquerda: Marca & Logo Brilha+ */}
        <div className="flex flex-col items-center">
          <div className="animate-float flex items-center justify-center relative pt-2 pb-2">
            <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[85%] h-24 rounded-full bg-primary/[0.05] blur-3xl z-0 pointer-events-none" />
            <img
              src={getBrilhaLogoSrc('dark')}
              alt="Brilha+ Logo"
              className="w-[220px] sm:w-[280px] md:w-[300px] lg:w-[400px] 2xl:w-[440px] h-auto object-contain relative z-10 drop-shadow-glow-primary select-none pointer-events-none"
              onError={(e) => {
                e.currentTarget.onerror = null;
                e.currentTarget.src = getBrilhaLogoFallbackSrc('dark', true);
              }}
            />
          </div>
          <div className="mt-2 text-center">
            <p className="text-primary font-bold tracking-[0.3em] uppercase text-xs opacity-80">
              Performance &amp; Engajamento
            </p>
          </div>
        </div>

        {/* Coluna Direita: Formulário de Autenticação */}
        <div className="w-full max-w-sm flex flex-col z-10">
          {error && (
            <div className="bg-red-500/10 border border-red-500/50 text-red-200 p-3.5 rounded-xl text-center text-sm font-medium shadow-sm mb-6 animate-in fade-in">
              {error}
            </div>
          )}

          <form className="space-y-4" onSubmit={handleLogin}>
            <div className="relative">
              <label htmlFor="userId" className="sr-only">Matrícula</label>
              <User size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none" />
              <input
                id="userId"
                name="userId"
                type="text"
                required
                autoComplete="username"
                className="dark-autofill w-full glass-bento border border-transparent hover:border-primary/60 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/30 transition-all text-light-text-main dark:text-text-main rounded-full pl-11 pr-4 py-3.5 placeholder:text-light-text-muted dark:placeholder:text-text-muted text-sm shadow-inner"
                placeholder="Matrícula"
              />
            </div>

            <div className="relative">
              <label htmlFor="password" className="sr-only">Senha</label>
              <Lock size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none" />
              <input
                id="password"
                name="password"
                type={showPassword ? "text" : "password"}
                required
                autoComplete="current-password"
                className="dark-autofill w-full glass-bento border border-transparent hover:border-primary/60 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/30 transition-all text-light-text-main dark:text-text-main rounded-full pl-11 pr-11 py-3.5 placeholder:text-light-text-muted dark:placeholder:text-text-muted text-sm shadow-inner"
                placeholder="Senha"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-4 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted hover:text-primary transition-colors cursor-pointer"
                title={showPassword ? "Ocultar senha" : "Ver senha"}
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>

            <div className="pt-2">
              <button
                type="submit"
                disabled={loading}
                className="w-full flex items-center justify-center py-3.5 px-6 border border-primary/40 text-sm font-bold rounded-full text-slate-950 bg-primary hover:brightness-110 active:scale-[0.98] focus:outline-none transition-all shadow-md shadow-primary/20 hover:shadow-lg hover:shadow-primary/30 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer tracking-wider uppercase"
              >
                {loading ? 'Autenticando...' : 'Entrar'}
              </button>
            </div>

            <div className="mt-4 text-center">
              <p className="text-[11px] text-light-text-muted dark:text-text-muted leading-relaxed">
                Primeiro acesso? Entre com sua matrícula e a senha provisória para iniciar o tour de boas-vindas.
              </p>
            </div>

          </form>
        </div>
      </div>
    </>
  );
}
