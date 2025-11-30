import { AlertCircle, CheckCircle2, Info, AlertTriangle, X } from 'lucide-react';

const variants = {
  info: {
    bg: 'bg-gradient-to-r from-blue-50 to-blue-100/80',
    border: 'border-blue-200',
    icon: Info,
    iconBg: 'bg-blue-100',
    iconColor: 'text-blue-600',
    titleColor: 'text-blue-800',
    textColor: 'text-blue-700',
  },
  success: {
    bg: 'bg-gradient-to-r from-emerald-50 to-emerald-100/80',
    border: 'border-emerald-200',
    icon: CheckCircle2,
    iconBg: 'bg-emerald-100',
    iconColor: 'text-emerald-600',
    titleColor: 'text-emerald-800',
    textColor: 'text-emerald-700',
  },
  warning: {
    bg: 'bg-gradient-to-r from-amber-50 to-amber-100/80',
    border: 'border-amber-200',
    icon: AlertTriangle,
    iconBg: 'bg-amber-100',
    iconColor: 'text-amber-600',
    titleColor: 'text-amber-800',
    textColor: 'text-amber-700',
  },
  error: {
    bg: 'bg-gradient-to-r from-red-50 to-red-100/80',
    border: 'border-red-200',
    icon: AlertCircle,
    iconBg: 'bg-red-100',
    iconColor: 'text-red-600',
    titleColor: 'text-red-800',
    textColor: 'text-red-700',
  },
};

export default function Alert({
  variant = 'info',
  title,
  children,
  icon: CustomIcon,
  action,
  onDismiss,
  className = '',
}) {
  const config = variants[variant] || variants.info;
  const Icon = CustomIcon || config.icon;

  return (
    <div className={`
      ${config.bg} border ${config.border} rounded-2xl p-4
      transition-all duration-200
      ${className}
    `}>
      <div className="flex gap-4">
        <div className={`
          flex-shrink-0 w-10 h-10 rounded-xl ${config.iconBg}
          flex items-center justify-center
        `}>
          <Icon size={20} className={config.iconColor} />
        </div>
        
        <div className="flex-1 min-w-0">
          {title && (
            <h4 className={`font-semibold ${config.titleColor} mb-0.5`}>
              {title}
            </h4>
          )}
          <div className={`text-sm ${config.textColor}`}>
            {children}
          </div>
          {action && (
            <div className="mt-3">
              {action}
            </div>
          )}
        </div>
        
        {onDismiss && (
          <button
            onClick={onDismiss}
            className={`
              flex-shrink-0 p-1.5 rounded-lg
              ${config.textColor} hover:${config.iconBg}
              transition-colors
            `}
          >
            <X size={16} />
          </button>
        )}
      </div>
    </div>
  );
}

export function AlertBanner({
  variant = 'info',
  children,
  icon: CustomIcon,
  action,
  onDismiss,
  className = '',
}) {
  const config = variants[variant] || variants.info;
  const Icon = CustomIcon || config.icon;

  return (
    <div className={`
      ${config.bg} border-b ${config.border} px-4 py-3
      ${className}
    `}>
      <div className="flex items-center justify-center gap-3 max-w-7xl mx-auto">
        <Icon size={18} className={config.iconColor} />
        <span className={`text-sm font-medium ${config.textColor}`}>
          {children}
        </span>
        {action && (
          <div className="ml-2">
            {action}
          </div>
        )}
        {onDismiss && (
          <button
            onClick={onDismiss}
            className={`ml-auto p-1 rounded ${config.textColor} hover:opacity-75 transition-opacity`}
          >
            <X size={14} />
          </button>
        )}
      </div>
    </div>
  );
}
