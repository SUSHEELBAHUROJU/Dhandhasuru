import { TrendingUp, TrendingDown, Minus } from 'lucide-react';

const colorConfig = {
  orange: {
    bg: 'bg-gradient-to-br from-orange-50 to-orange-100/50',
    iconBg: 'bg-gradient-to-br from-orange-500 to-orange-400',
    iconBgLight: 'bg-orange-100',
    text: 'text-orange-600',
    border: 'border-orange-200/50',
  },
  green: {
    bg: 'bg-gradient-to-br from-emerald-50 to-emerald-100/50',
    iconBg: 'bg-gradient-to-br from-emerald-500 to-emerald-400',
    iconBgLight: 'bg-emerald-100',
    text: 'text-emerald-600',
    border: 'border-emerald-200/50',
  },
  blue: {
    bg: 'bg-gradient-to-br from-blue-50 to-blue-100/50',
    iconBg: 'bg-gradient-to-br from-blue-500 to-blue-400',
    iconBgLight: 'bg-blue-100',
    text: 'text-blue-600',
    border: 'border-blue-200/50',
  },
  purple: {
    bg: 'bg-gradient-to-br from-purple-50 to-purple-100/50',
    iconBg: 'bg-gradient-to-br from-purple-500 to-purple-400',
    iconBgLight: 'bg-purple-100',
    text: 'text-purple-600',
    border: 'border-purple-200/50',
  },
  amber: {
    bg: 'bg-gradient-to-br from-amber-50 to-amber-100/50',
    iconBg: 'bg-gradient-to-br from-amber-500 to-amber-400',
    iconBgLight: 'bg-amber-100',
    text: 'text-amber-600',
    border: 'border-amber-200/50',
  },
  red: {
    bg: 'bg-gradient-to-br from-red-50 to-red-100/50',
    iconBg: 'bg-gradient-to-br from-red-500 to-red-400',
    iconBgLight: 'bg-red-100',
    text: 'text-red-600',
    border: 'border-red-200/50',
  },
  cyan: {
    bg: 'bg-gradient-to-br from-cyan-50 to-cyan-100/50',
    iconBg: 'bg-gradient-to-br from-cyan-500 to-cyan-400',
    iconBgLight: 'bg-cyan-100',
    text: 'text-cyan-600',
    border: 'border-cyan-200/50',
  },
  slate: {
    bg: 'bg-gradient-to-br from-slate-50 to-slate-100/50',
    iconBg: 'bg-gradient-to-br from-slate-600 to-slate-500',
    iconBgLight: 'bg-slate-100',
    text: 'text-slate-600',
    border: 'border-slate-200/50',
  },
};

export default function StatsCard({ 
  title, 
  value, 
  icon: Icon, 
  color = 'orange',
  trend,
  trendValue,
  subtitle,
  loading = false,
  variant = 'default',
  className = '',
}) {
  const config = colorConfig[color] || colorConfig.orange;

  if (loading) {
    return (
      <div className={`relative p-5 bg-white rounded-2xl border border-slate-100 overflow-hidden ${className}`}>
        <div className="flex items-start justify-between">
          <div className="space-y-3 flex-1">
            <div className="skeleton h-4 w-24"></div>
            <div className="skeleton h-8 w-32"></div>
            <div className="skeleton h-3 w-20"></div>
          </div>
          <div className="skeleton h-12 w-12 rounded-xl"></div>
        </div>
      </div>
    );
  }

  const TrendIcon = trend === 'up' ? TrendingUp : trend === 'down' ? TrendingDown : Minus;
  const trendColor = trend === 'up' ? 'text-emerald-600 bg-emerald-50' : 
                     trend === 'down' ? 'text-red-600 bg-red-50' : 
                     'text-slate-500 bg-slate-50';

  if (variant === 'gradient') {
    return (
      <div className={`
        relative p-5 rounded-2xl overflow-hidden
        ${config.bg} border ${config.border}
        transition-all duration-300 hover:shadow-lg hover:-translate-y-0.5
        group ${className}
      `}>
        <div className="absolute top-0 right-0 w-24 h-24 opacity-10 pointer-events-none">
          {Icon && <Icon className="w-full h-full" />}
        </div>
        
        <div className="relative flex items-start justify-between">
          <div className="space-y-1">
            <p className="text-sm font-medium text-slate-600">{title}</p>
            <p className="text-2xl font-bold text-slate-900 tracking-tight">{value}</p>
            {subtitle && (
              <p className="text-xs text-slate-500 mt-1">{subtitle}</p>
            )}
          </div>
          
          {Icon && (
            <div className={`
              w-11 h-11 rounded-xl flex items-center justify-center
              ${config.iconBgLight} ${config.text}
              transition-transform duration-300 group-hover:scale-110
            `}>
              <Icon size={22} strokeWidth={2} />
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className={`
      relative p-5 bg-white rounded-2xl border border-slate-100 overflow-hidden
      transition-all duration-300 hover:shadow-lg hover:shadow-slate-200/50 hover:-translate-y-0.5
      group ${className}
    `}>
      <div className="absolute top-0 right-0 w-32 h-32 opacity-[0.03] pointer-events-none">
        {Icon && <Icon className="w-full h-full" />}
      </div>
      
      <div className="flex items-start justify-between relative">
        <div className="space-y-1">
          <p className="text-sm font-medium text-slate-500">{title}</p>
          <p className="text-2xl font-bold text-slate-900 tracking-tight">{value}</p>
          
          {(trend || subtitle) && (
            <div className="flex items-center gap-2 pt-1">
              {trend && trendValue && (
                <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold ${trendColor}`}>
                  <TrendIcon size={12} />
                  {trendValue}
                </span>
              )}
              {subtitle && (
                <span className="text-xs text-slate-400">{subtitle}</span>
              )}
            </div>
          )}
        </div>
        
        {Icon && (
          <div className={`
            w-12 h-12 rounded-xl flex items-center justify-center text-white shadow-lg
            ${config.iconBg}
            transition-transform duration-300 group-hover:scale-110
          `}>
            <Icon size={22} strokeWidth={2} />
          </div>
        )}
      </div>
    </div>
  );
}

export function StatsCardCompact({ 
  title, 
  value, 
  icon: Icon, 
  color = 'orange',
  className = '',
}) {
  const config = colorConfig[color] || colorConfig.orange;

  return (
    <div className={`
      flex items-center gap-4 p-4 rounded-xl border transition-all duration-200
      ${config.bg} ${config.border} hover:shadow-md
      ${className}
    `}>
      {Icon && (
        <div className={`
          w-10 h-10 rounded-lg flex items-center justify-center text-white
          ${config.iconBg}
        `}>
          <Icon size={18} />
        </div>
      )}
      <div>
        <p className="text-xs font-medium text-slate-500 uppercase tracking-wider">{title}</p>
        <p className="text-lg font-bold text-slate-900">{value}</p>
      </div>
    </div>
  );
}
