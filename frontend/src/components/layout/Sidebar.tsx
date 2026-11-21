import React from 'react';
import { Columns, Network, Activity } from 'lucide-react';
import { NavLink } from 'react-router-dom';

const Sidebar = () => {
  const menuItems = [
    { name: 'Dashboard', icon: <Activity size={20} />, path: '/dashboard' },
    { name: 'Projects', icon: <Columns size={20} />, path: '/projects' },
  ];

  return (
    <aside className="w-64 bg-surface border-r-[3px] border-ink h-screen flex flex-col shrink-0">
      <div className="h-16 flex items-center px-6 border-b-[3px] border-ink">
        <div className="w-9 h-9 bg-teal rounded-field flex items-center justify-center mr-3 border-2 border-ink shadow-frame-sm">
          <Network size={20} className="text-white" />
        </div>
        <div>
          <h1 className="font-bold text-lg text-ink tracking-tight leading-none">GLPO AI</h1>
          <span className="text-[10px] text-ink/50 font-medium tracking-wide">RCPSP Optimizer</span>
        </div>
      </div>
      
      <div className="flex-1 py-6 px-4 space-y-1.5">
        <div className="text-[11px] font-bold text-ink/50 uppercase tracking-wider mb-3 px-2">
          Menu
        </div>
        {menuItems.map((item) => (
          <NavLink
            key={item.name}
            to={item.path}
            className={({ isActive }) =>
              `flex items-center px-3 py-2.5 rounded-field text-sm font-semibold transition-all ${
                isActive 
                  ? 'bg-teal/15 text-teal font-bold border-2 border-ink shadow-frame-sm' 
                  : 'text-ink/70 hover:bg-canvas hover:text-ink border-2 border-transparent hover:border-ink/20'
              }`
            }
          >
            <span className="mr-3">{item.icon}</span>
            {item.name}
          </NavLink>
        ))}
      </div>
      
    </aside>
  );
};

export default Sidebar;
