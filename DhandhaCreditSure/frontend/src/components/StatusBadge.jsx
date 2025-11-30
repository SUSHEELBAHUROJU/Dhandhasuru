const statusConfig = {
  pending: { 
    bg: 'bg-gradient-to-r from-amber-50 to-amber-100', 
    text: 'text-amber-700', 
    dot: 'bg-amber-500',
    border: 'border-amber-200'
  },
  documents_submitted: { 
    bg: 'bg-gradient-to-r from-blue-50 to-blue-100', 
    text: 'text-blue-700', 
    dot: 'bg-blue-500',
    border: 'border-blue-200'
  },
  under_review: { 
    bg: 'bg-gradient-to-r from-indigo-50 to-indigo-100', 
    text: 'text-indigo-700', 
    dot: 'bg-indigo-500',
    border: 'border-indigo-200'
  },
  approved: { 
    bg: 'bg-gradient-to-r from-emerald-50 to-emerald-100', 
    text: 'text-emerald-700', 
    dot: 'bg-emerald-500',
    border: 'border-emerald-200'
  },
  rejected: { 
    bg: 'bg-gradient-to-r from-red-50 to-red-100', 
    text: 'text-red-700', 
    dot: 'bg-red-500',
    border: 'border-red-200'
  },
  active: { 
    bg: 'bg-gradient-to-r from-blue-50 to-blue-100', 
    text: 'text-blue-700', 
    dot: 'bg-blue-500',
    border: 'border-blue-200'
  },
  completed: { 
    bg: 'bg-gradient-to-r from-slate-50 to-slate-100', 
    text: 'text-slate-600', 
    dot: 'bg-slate-500',
    border: 'border-slate-200'
  },
  overdue: { 
    bg: 'bg-gradient-to-r from-red-50 to-red-100', 
    text: 'text-red-700', 
    dot: 'bg-red-500',
    border: 'border-red-200',
    pulse: true
  },
  paid: { 
    bg: 'bg-gradient-to-r from-emerald-50 to-emerald-100', 
    text: 'text-emerald-700', 
    dot: 'bg-emerald-500',
    border: 'border-emerald-200'
  },
  defaulted: { 
    bg: 'bg-gradient-to-r from-red-100 to-red-200', 
    text: 'text-red-800', 
    dot: 'bg-red-600',
    border: 'border-red-300',
    pulse: true
  },
  guaranteed: { 
    bg: 'bg-gradient-to-r from-purple-50 to-purple-100', 
    text: 'text-purple-700', 
    dot: 'bg-purple-500',
    border: 'border-purple-200'
  },
  processing: { 
    bg: 'bg-gradient-to-r from-sky-50 to-sky-100', 
    text: 'text-sky-700', 
    dot: 'bg-sky-500',
    border: 'border-sky-200',
    pulse: true
  },
  draft: { 
    bg: 'bg-gradient-to-r from-slate-50 to-slate-100', 
    text: 'text-slate-500', 
    dot: 'bg-slate-400',
    border: 'border-slate-200'
  },
  issued: { 
    bg: 'bg-gradient-to-r from-sky-50 to-sky-100', 
    text: 'text-sky-700', 
    dot: 'bg-sky-500',
    border: 'border-sky-200'
  },
  dispatched: { 
    bg: 'bg-gradient-to-r from-indigo-50 to-indigo-100', 
    text: 'text-indigo-700', 
    dot: 'bg-indigo-500',
    border: 'border-indigo-200'
  },
  due: { 
    bg: 'bg-gradient-to-r from-amber-50 to-amber-100', 
    text: 'text-amber-700', 
    dot: 'bg-amber-500',
    border: 'border-amber-200'
  },
  partially_paid: { 
    bg: 'bg-gradient-to-r from-cyan-50 to-cyan-100', 
    text: 'text-cyan-700', 
    dot: 'bg-cyan-500',
    border: 'border-cyan-200'
  },
  disputed: { 
    bg: 'bg-gradient-to-r from-orange-50 to-orange-100', 
    text: 'text-orange-700', 
    dot: 'bg-orange-500',
    border: 'border-orange-200'
  },
  closed: { 
    bg: 'bg-gradient-to-r from-slate-50 to-slate-100', 
    text: 'text-slate-600', 
    dot: 'bg-slate-400',
    border: 'border-slate-200'
  },
  cancelled: { 
    bg: 'bg-gradient-to-r from-slate-50 to-slate-100', 
    text: 'text-slate-500', 
    dot: 'bg-slate-400',
    border: 'border-slate-200'
  },
  success: { 
    bg: 'bg-gradient-to-r from-emerald-50 to-emerald-100', 
    text: 'text-emerald-700', 
    dot: 'bg-emerald-500',
    border: 'border-emerald-200'
  },
  error: { 
    bg: 'bg-gradient-to-r from-red-50 to-red-100', 
    text: 'text-red-700', 
    dot: 'bg-red-500',
    border: 'border-red-200'
  },
  warning: { 
    bg: 'bg-gradient-to-r from-amber-50 to-amber-100', 
    text: 'text-amber-700', 
    dot: 'bg-amber-500',
    border: 'border-amber-200'
  },
  info: { 
    bg: 'bg-gradient-to-r from-blue-50 to-blue-100', 
    text: 'text-blue-700', 
    dot: 'bg-blue-500',
    border: 'border-blue-200'
  },
  not_started: { 
    bg: 'bg-gradient-to-r from-slate-50 to-slate-100', 
    text: 'text-slate-500', 
    dot: 'bg-slate-400',
    border: 'border-slate-200'
  },
};

const defaultConfig = { 
  bg: 'bg-gradient-to-r from-slate-50 to-slate-100', 
  text: 'text-slate-600', 
  dot: 'bg-slate-400',
  border: 'border-slate-200'
};

const formatLabel = (status) => {
  const labelMap = {
    'documents_submitted': 'Pending Review',
    'under_review': 'Under Review',
    'partially_paid': 'Partial',
    'not_started': 'Not Started',
  };
  return labelMap[status] || status?.replace(/_/g, ' ');
};

export default function StatusBadge({ 
  status, 
  className = '', 
  showDot = true, 
  size = 'sm',
  showBorder = false,
}) {
  const config = statusConfig[status?.toLowerCase()] || defaultConfig;
  const sizeClasses = {
    xs: 'px-2 py-0.5 text-[10px]',
    sm: 'px-2.5 py-1 text-xs',
    md: 'px-3 py-1.5 text-sm',
  };
  
  return (
    <span className={`
      inline-flex items-center gap-1.5 rounded-full font-semibold capitalize
      ${config.bg} ${config.text} ${sizeClasses[size]}
      ${showBorder ? `border ${config.border}` : ''}
      transition-all duration-200
      ${className}
    `}>
      {showDot && (
        <span className={`
          w-1.5 h-1.5 rounded-full ${config.dot}
          ${config.pulse ? 'animate-pulse' : ''}
        `} />
      )}
      {formatLabel(status)}
    </span>
  );
}

export function StatusDot({ status, size = 'sm', className = '' }) {
  const config = statusConfig[status?.toLowerCase()] || defaultConfig;
  const sizeClasses = {
    xs: 'w-2 h-2',
    sm: 'w-2.5 h-2.5',
    md: 'w-3 h-3',
  };
  
  return (
    <span 
      className={`
        inline-block rounded-full ${config.dot} ${sizeClasses[size]}
        ${config.pulse ? 'animate-pulse' : ''}
        ${className}
      `}
      title={formatLabel(status)}
    />
  );
}
