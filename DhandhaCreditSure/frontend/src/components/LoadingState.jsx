export default function LoadingState({ 
  size = 'md',
  text = 'Loading...',
  showText = true,
  className = '',
  color = 'orange',
}) {
  const sizeClasses = {
    sm: { spinner: 'w-6 h-6', wrapper: 'py-4' },
    md: { spinner: 'w-10 h-10', wrapper: 'py-8' },
    lg: { spinner: 'w-14 h-14', wrapper: 'py-12' },
  };

  const colorClasses = {
    orange: 'border-orange-200 border-t-orange-500',
    purple: 'border-purple-200 border-t-purple-500',
    blue: 'border-blue-200 border-t-blue-500',
    green: 'border-emerald-200 border-t-emerald-500',
  };

  const config = sizeClasses[size] || sizeClasses.md;

  return (
    <div className={`flex flex-col items-center justify-center ${config.wrapper} ${className}`}>
      <div className={`${config.spinner} rounded-full border-4 ${colorClasses[color]} animate-spin`}></div>
      {showText && (
        <p className="mt-4 text-sm font-medium text-slate-500">{text}</p>
      )}
    </div>
  );
}

export function PageLoader({ text = 'Loading...', color = 'orange' }) {
  return (
    <div className="min-h-[400px] flex items-center justify-center">
      <LoadingState size="lg" text={text} color={color} />
    </div>
  );
}

export function InlineLoader({ size = 'sm', className = '' }) {
  const sizeClasses = {
    xs: 'w-3 h-3 border-2',
    sm: 'w-4 h-4 border-2',
    md: 'w-5 h-5 border-2',
  };

  return (
    <div className={`${sizeClasses[size]} rounded-full border-orange-200 border-t-orange-500 animate-spin ${className}`}></div>
  );
}

export function TableSkeleton({ rows = 5, columns = 4, className = '' }) {
  return (
    <div className={`overflow-hidden ${className}`}>
      <div className="bg-slate-50 border-b border-slate-100">
        <div className="grid gap-4 px-6 py-3" style={{ gridTemplateColumns: `repeat(${columns}, 1fr)` }}>
          {Array.from({ length: columns }).map((_, i) => (
            <div key={i} className="skeleton h-4 w-20"></div>
          ))}
        </div>
      </div>
      {Array.from({ length: rows }).map((_, rowIndex) => (
        <div key={rowIndex} className="border-b border-slate-50">
          <div className="grid gap-4 px-6 py-4" style={{ gridTemplateColumns: `repeat(${columns}, 1fr)` }}>
            {Array.from({ length: columns }).map((_, colIndex) => (
              <div 
                key={colIndex} 
                className="skeleton h-4" 
                style={{ width: `${60 + Math.random() * 30}%` }}
              ></div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

export function CardSkeleton({ className = '' }) {
  return (
    <div className={`bg-white rounded-2xl border border-slate-100 overflow-hidden ${className}`}>
      <div className="p-6 border-b border-slate-100">
        <div className="skeleton h-5 w-32"></div>
      </div>
      <div className="p-6 space-y-4">
        <div className="skeleton h-4 w-full"></div>
        <div className="skeleton h-4 w-3/4"></div>
        <div className="skeleton h-4 w-1/2"></div>
      </div>
    </div>
  );
}

export function StatsSkeleton({ count = 4, className = '' }) {
  return (
    <div className={`grid grid-cols-2 lg:grid-cols-${count} gap-4 ${className}`}>
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="bg-white rounded-2xl border border-slate-100 p-5">
          <div className="flex items-start justify-between">
            <div className="space-y-3 flex-1">
              <div className="skeleton h-4 w-20"></div>
              <div className="skeleton h-7 w-28"></div>
            </div>
            <div className="skeleton h-12 w-12 rounded-xl"></div>
          </div>
        </div>
      ))}
    </div>
  );
}
