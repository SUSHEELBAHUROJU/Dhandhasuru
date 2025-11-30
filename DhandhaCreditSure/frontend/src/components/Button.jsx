const variants = {
  primary: 'bg-gradient-to-r from-orange-500 to-orange-400 text-white hover:from-orange-600 hover:to-orange-500 shadow-lg shadow-orange-500/25 hover:shadow-orange-500/40',
  secondary: 'bg-slate-100 text-slate-700 hover:bg-slate-200 border border-slate-200',
  success: 'bg-gradient-to-r from-emerald-500 to-emerald-400 text-white hover:from-emerald-600 hover:to-emerald-500 shadow-lg shadow-emerald-500/25',
  danger: 'bg-gradient-to-r from-red-500 to-red-400 text-white hover:from-red-600 hover:to-red-500 shadow-lg shadow-red-500/25',
  warning: 'bg-gradient-to-r from-amber-500 to-amber-400 text-white hover:from-amber-600 hover:to-amber-500 shadow-lg shadow-amber-500/25',
  outline: 'border-2 border-orange-500 text-orange-500 hover:bg-orange-50 hover:border-orange-600',
  'outline-slate': 'border-2 border-slate-300 text-slate-600 hover:bg-slate-50 hover:border-slate-400',
  ghost: 'text-slate-600 hover:bg-slate-100 hover:text-slate-900',
  'ghost-danger': 'text-red-500 hover:bg-red-50 hover:text-red-600',
  link: 'text-orange-500 hover:text-orange-600 underline-offset-4 hover:underline p-0',
};

const sizes = {
  xs: 'px-3 py-1.5 text-xs gap-1',
  sm: 'px-4 py-2 text-sm gap-1.5',
  md: 'px-5 py-2.5 text-sm gap-2',
  lg: 'px-6 py-3 text-base gap-2',
  xl: 'px-8 py-4 text-lg gap-2.5',
};

export default function Button({ 
  children, 
  variant = 'primary', 
  size = 'md', 
  className = '', 
  disabled = false,
  loading = false,
  rounded = 'lg',
  icon,
  iconPosition = 'left',
  fullWidth = false,
  ...props 
}) {
  const roundedClass = {
    none: 'rounded-none',
    sm: 'rounded-md',
    md: 'rounded-lg',
    lg: 'rounded-xl',
    full: 'rounded-full',
  }[rounded] || 'rounded-xl';
  
  return (
    <button
      className={`
        inline-flex items-center justify-center font-semibold
        transition-all duration-200 ease-out
        focus:outline-none focus:ring-2 focus:ring-orange-500/50 focus:ring-offset-2
        disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none disabled:shadow-none
        hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.98]
        ${variants[variant]} ${sizes[size]} ${roundedClass}
        ${fullWidth ? 'w-full' : ''}
        ${className}
      `}
      disabled={disabled || loading}
      {...props}
    >
      {loading ? (
        <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
        </svg>
      ) : icon && iconPosition === 'left' ? (
        icon
      ) : null}
      {children}
      {!loading && icon && iconPosition === 'right' ? icon : null}
    </button>
  );
}

export function IconButton({
  icon,
  variant = 'ghost',
  size = 'md',
  className = '',
  tooltip,
  ...props
}) {
  const sizeClasses = {
    sm: 'w-8 h-8',
    md: 'w-10 h-10',
    lg: 'w-12 h-12',
  };

  const iconSizes = {
    sm: 16,
    md: 18,
    lg: 22,
  };

  const button = (
    <button
      className={`
        inline-flex items-center justify-center rounded-xl
        transition-all duration-200
        focus:outline-none focus:ring-2 focus:ring-orange-500/50 focus:ring-offset-2
        disabled:opacity-50 disabled:cursor-not-allowed
        hover:scale-105 active:scale-95
        ${variants[variant]} ${sizeClasses[size]} ${className}
      `}
      {...props}
    >
      {icon}
    </button>
  );

  if (tooltip) {
    return (
      <div className="tooltip" data-tooltip={tooltip}>
        {button}
      </div>
    );
  }

  return button;
}

export function ButtonGroup({ children, className = '' }) {
  return (
    <div className={`inline-flex rounded-xl overflow-hidden border border-slate-200 ${className}`}>
      {children}
    </div>
  );
}

export function ButtonGroupItem({ children, active = false, ...props }) {
  return (
    <button
      className={`
        px-4 py-2 text-sm font-medium transition-all duration-200
        border-r border-slate-200 last:border-r-0
        ${active 
          ? 'bg-orange-500 text-white' 
          : 'bg-white text-slate-600 hover:bg-slate-50'
        }
      `}
      {...props}
    >
      {children}
    </button>
  );
}
