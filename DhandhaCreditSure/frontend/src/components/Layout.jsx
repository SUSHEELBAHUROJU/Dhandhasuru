import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { 
  Home, FileText, Shield, CreditCard, Bell, LogOut, 
  Users, BarChart3, Wallet, Building2, UserCheck, ChevronRight,
  Menu, X, Settings, HelpCircle
} from 'lucide-react';
import { useState } from 'react';

const roleNavItems = {
  retailer: [
    { path: '/retailer', icon: Home, label: 'Dashboard' },
    { path: '/retailer/kyc', icon: UserCheck, label: 'KYC Status' },
    { path: '/retailer/credit', icon: CreditCard, label: 'Credit Limit' },
    { path: '/retailer/invoices', icon: FileText, label: 'My Invoices' },
    { path: '/retailer/payments', icon: Wallet, label: 'Payments' },
  ],
  supplier: [
    { path: '/supplier', icon: Home, label: 'Dashboard' },
    { path: '/supplier/invoices', icon: FileText, label: 'Invoices' },
    { path: '/supplier/guarantees', icon: Shield, label: 'Guarantees' },
  ],
  fintech: [
    { path: '/fintech', icon: Home, label: 'Dashboard' },
    { path: '/fintech/loans', icon: CreditCard, label: 'Loan Requests' },
    { path: '/fintech/active', icon: FileText, label: 'Active Loans' },
    { path: '/fintech/collections', icon: Wallet, label: 'Collections' },
  ],
  admin: [
    { path: '/admin', icon: Home, label: 'Dashboard' },
    { path: '/admin/users', icon: Users, label: 'Users' },
    { path: '/admin/kyc', icon: UserCheck, label: 'KYC Approvals' },
    { path: '/admin/guarantees', icon: Shield, label: 'Guarantees' },
    { path: '/admin/loans', icon: CreditCard, label: 'Loans' },
    { path: '/admin/ledger', icon: BarChart3, label: 'Ledger' },
  ],
};

const roleConfig = {
  retailer: { 
    gradient: 'from-orange-500 to-orange-400', 
    label: 'Retailer Portal', 
    accent: 'orange',
    bgGradient: 'from-orange-500 via-orange-400 to-amber-400'
  },
  supplier: { 
    gradient: 'from-emerald-500 to-emerald-400', 
    label: 'Supplier Portal', 
    accent: 'emerald',
    bgGradient: 'from-emerald-500 via-emerald-400 to-teal-400'
  },
  fintech: { 
    gradient: 'from-blue-500 to-blue-400', 
    label: 'NBFC Portal', 
    accent: 'blue',
    bgGradient: 'from-blue-500 via-blue-400 to-cyan-400'
  },
  admin: { 
    gradient: 'from-purple-500 to-purple-400', 
    label: 'Admin Portal', 
    accent: 'purple',
    bgGradient: 'from-purple-500 via-purple-400 to-fuchsia-400'
  },
};

export default function Layout({ children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const role = user?.role?.toLowerCase() || 'retailer';
  const navItems = roleNavItems[role] || roleNavItems.retailer;
  const config = roleConfig[role] || roleConfig.retailer;

  return (
    <div className="min-h-screen bg-slate-50 flex">
      <button
        onClick={() => setSidebarOpen(!sidebarOpen)}
        className="lg:hidden fixed top-4 left-4 z-50 w-11 h-11 bg-white rounded-xl shadow-lg flex items-center justify-center text-slate-600 hover:text-slate-900 transition-colors"
      >
        {sidebarOpen ? <X size={22} /> : <Menu size={22} />}
      </button>

      {sidebarOpen && (
        <div 
          className="lg:hidden fixed inset-0 bg-slate-900/50 backdrop-blur-sm z-40 transition-opacity"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside className={`
        fixed lg:sticky top-0 left-0 z-40 h-screen w-72 bg-white flex flex-col
        shadow-xl shadow-slate-200/50 lg:shadow-none lg:border-r lg:border-slate-100
        transform transition-transform duration-300 ease-out
        ${sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}
      `}>
        <div className={`relative p-5 bg-gradient-to-br ${config.bgGradient} overflow-hidden`}>
          <div className="absolute inset-0 bg-[url('data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNjAiIGhlaWdodD0iNjAiIHZpZXdCb3g9IjAgMCA2MCA2MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48ZyBmaWxsPSJub25lIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiPjxwYXRoIGQ9Ik0zNiAxOGMzLjMxNCAwIDYgMi42ODYgNiA2cy0yLjY4NiA2LTYgNi02LTIuNjg2LTYtNiAyLjY4Ni02IDYtNiIgc3Ryb2tlPSJyZ2JhKDI1NSwyNTUsMjU1LDAuMikiIHN0cm9rZS13aWR0aD0iMiIvPjwvZz48L3N2Zz4=')] opacity-30" />
          
          <div className="relative flex items-center gap-3">
            <div className="w-11 h-11 bg-white/20 backdrop-blur rounded-xl flex items-center justify-center shadow-lg">
              <Building2 className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-white tracking-tight">DhandhaSuruu</h1>
              <p className="text-xs text-white/80 font-medium">{config.label}</p>
            </div>
          </div>
        </div>
        
        <nav className="flex-1 p-4 overflow-y-auto scrollbar-thin">
          <p className="px-3 text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-3">
            Navigation
          </p>
          <ul className="space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = location.pathname === item.path;
              return (
                <li key={item.path}>
                  <Link
                    to={item.path}
                    onClick={() => setSidebarOpen(false)}
                    className={`
                      flex items-center gap-3 px-3 py-2.5 rounded-xl transition-all duration-200
                      group relative
                      ${isActive 
                        ? `bg-gradient-to-r ${config.gradient} text-white shadow-md` 
                        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                      }
                    `}
                  >
                    <span className={`
                      w-9 h-9 rounded-lg flex items-center justify-center transition-all
                      ${isActive 
                        ? 'bg-white/20' 
                        : 'bg-slate-100 group-hover:bg-white group-hover:shadow'
                      }
                    `}>
                      <Icon size={18} className={isActive ? 'text-white' : ''} />
                    </span>
                    <span className="font-medium">{item.label}</span>
                    {isActive && (
                      <ChevronRight size={16} className="ml-auto opacity-80" />
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="p-4 border-t border-slate-100">
          <div className="flex items-center gap-3 p-3 bg-gradient-to-r from-slate-50 to-slate-100 rounded-xl mb-3">
            <div className={`
              w-11 h-11 rounded-xl bg-gradient-to-br ${config.gradient} 
              flex items-center justify-center text-white font-bold text-lg
              shadow-lg
            `}>
              {user?.email?.[0]?.toUpperCase() || 'U'}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-slate-900 truncate">
                {user?.business_name || user?.email?.split('@')[0] || 'User'}
              </p>
              <p className="text-xs text-slate-500 capitalize font-medium">{role}</p>
            </div>
          </div>
          
          <button
            onClick={handleLogout}
            className="flex items-center gap-3 w-full px-3 py-2.5 text-sm font-medium text-red-500 hover:bg-red-50 rounded-xl transition-all duration-200 group"
          >
            <span className="w-9 h-9 rounded-lg bg-red-50 group-hover:bg-red-100 flex items-center justify-center transition-colors">
              <LogOut size={18} />
            </span>
            Sign Out
          </button>
        </div>
      </aside>

      <main className="flex-1 min-h-screen">
        <div className="p-4 lg:p-8 pt-20 lg:pt-8 max-w-7xl mx-auto">
          {children}
        </div>
      </main>
    </div>
  );
}

export function PageHeader({ 
  title, 
  description, 
  action,
  breadcrumbs,
  className = '' 
}) {
  return (
    <div className={`mb-6 ${className}`}>
      {breadcrumbs && (
        <nav className="flex items-center gap-2 text-sm text-slate-500 mb-2">
          {breadcrumbs.map((crumb, i) => (
            <span key={i} className="flex items-center gap-2">
              {i > 0 && <ChevronRight size={14} className="text-slate-300" />}
              {crumb.href ? (
                <Link to={crumb.href} className="hover:text-slate-700 transition-colors">
                  {crumb.label}
                </Link>
              ) : (
                <span className="text-slate-700 font-medium">{crumb.label}</span>
              )}
            </span>
          ))}
        </nav>
      )}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">{title}</h1>
          {description && (
            <p className="text-slate-500 mt-1">{description}</p>
          )}
        </div>
        {action && (
          <div className="flex-shrink-0">
            {action}
          </div>
        )}
      </div>
    </div>
  );
}
