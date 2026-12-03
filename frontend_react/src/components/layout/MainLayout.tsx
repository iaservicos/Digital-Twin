import { useEffect } from 'react';
import { Outlet } from 'react-router-dom';
import TopBar from './TopBar';
import BottomNav from './BottomNav';
import { DesktopSidebar } from './DesktopSidebar';
import DatabricksSyncFloatingWidget from './DatabricksSyncFloatingWidget';
import InteractiveWaterRippleGrid from './InteractiveWaterRippleGrid';
import { useAlertStore } from '../../store/alertStore';
import { NotificationDrawer } from '../alerts/NotificationDrawer';
import { ModalNovoAlerta } from '../alerts/ModalNovoAlerta';
import { UnreadAlertModal } from '../alerts/UnreadAlertModal';
import { HelpCenterModal } from '../help/HelpCenterModal';
import { GuidedTour } from '../tour/GuidedTour';
import { BaseAtpSelectorPopover } from './BaseAtpSelectorPopover';

export default function MainLayout() {
  const { fetchAlertas } = useAlertStore();

  useEffect(() => {
    fetchAlertas();
  }, [fetchAlertas]);

  return (
    <div className="h-screen h-dvh w-screen overflow-hidden relative font-sans transition-colors flex flex-col lg:flex-row bg-light-background dark:bg-background">
      {/* Background Grid Estático (Dark e Light) */}
      <InteractiveWaterRippleGrid />

      {/* Mobile TopBar: Exibido apenas em telas menores (< lg) */}
      <div className="block lg:hidden relative z-20">
        <TopBar />
      </div>

      {/* Desktop Sidebar: Painel Congelado com Gradiente e scrollbar sutil */}
      <aside className="hidden lg:flex lg:w-56 xl:w-60 2xl:w-64 h-screen h-dvh flex-shrink-0 flex-col justify-between bg-gradient-to-r from-light-surface to-light-surface-elevated dark:from-surface dark:to-black border-r border-light-borderStrong dark:border-border p-3.5 xl:p-4 2xl:p-5 z-40 transition-colors overflow-y-auto scrollbar-subtle shadow-sidebar dark:shadow-sidebar-dark">
        <DesktopSidebar />
      </aside>

      {/* Área de Conteúdo Principal: Único container de rolagem vertical da aplicação */}
      <div className="flex-1 flex flex-col min-w-0 h-screen h-dvh overflow-y-auto overflow-x-hidden scrollbar-hide pb-20 sm:pb-24 lg:pb-0 pt-14 sm:pt-16 lg:pt-0 relative z-10">
        <main className="flex-1 w-full max-w-[105rem] mx-auto p-3 sm:p-4 md:p-5 xl:p-5 2xl:p-8 pb-6 xl:pb-6 2xl:pb-8">
          <Outlet />
        </main>
      </div>

      <DatabricksSyncFloatingWidget />

      {/* Mobile BottomNav: Exibido apenas em telas menores (< lg) */}
      <div className="block lg:hidden relative z-20">
        <BottomNav />
      </div>

      {/* Modais Globais de Alertas, Suporte e Tour */}
      <NotificationDrawer />
      <ModalNovoAlerta />
      <UnreadAlertModal />
      <HelpCenterModal />
      <GuidedTour />
      <BaseAtpSelectorPopover />
    </div>
  );
}

