import React from 'react';
import { Bell, Info } from 'lucide-react';

const Topbar = () => {
  return (
    <header className="h-16 bg-surface border-b-[3px] border-ink flex items-center justify-between px-6 z-10">
      <div className="flex items-center w-96">
        {/* Placeholder for future search or breadcrumbs */}
      </div>

      <div className="flex items-center space-x-3">
        <button className="p-2 rounded-field border border-ink/30 shadow-frame-sm text-ink/70 hover:text-ink hover:bg-canvas transition-all" aria-label="Thông tin">
          <Info size={18} />
        </button>
        <button className="relative p-2 rounded-field border border-ink/30 shadow-frame-sm text-ink/70 hover:text-ink hover:bg-canvas transition-all" aria-label="Thông báo">
          <Bell size={18} />
          <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-coral rounded-pill border border-ink"></span>
        </button>
        <div className="h-7 w-[2px] bg-ink/20"></div>
        <div className="flex items-center">
          {/* Dynamic project info can be added here later */}
        </div>
      </div>
    </header>
  );
};

export default Topbar;
