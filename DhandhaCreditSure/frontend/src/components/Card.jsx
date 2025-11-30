export function Card({ 
  children, 
  className = '', 
  hover = false, 
  padding = true,
  variant = 'default',
  noBorder = false,
}) {
  const variants = {
    default: 'bg-white',
    gradient: 'bg-gradient-to-br from-white to-slate-50',
    elevated: 'bg-white shadow-lg shadow-slate-200/50',
    glass: 'bg-white/80 backdrop-blur-xl',
  };

  return (
    <div className={`
      rounded-2xl
      ${variants[variant]}
      ${noBorder ? '' : 'border border-slate-100'}
      ${hover ? 'transition-all duration-300 hover:shadow-xl hover:shadow-slate-200/50 hover:-translate-y-1 cursor-pointer' : ''}
      ${padding ? '' : ''}
      ${className}
    `}>
      {children}
    </div>
  );
}

export function CardHeader({ children, className = '', action }) {
  return (
    <div className={`px-6 py-4 border-b border-slate-100 ${className}`}>
      {action ? (
        <div className="flex items-center justify-between">
          <div>{children}</div>
          {action}
        </div>
      ) : children}
    </div>
  );
}

export function CardTitle({ children, className = '', subtitle }) {
  return (
    <div>
      <h3 className={`text-lg font-bold text-slate-900 ${className}`}>
        {children}
      </h3>
      {subtitle && (
        <p className="text-sm text-slate-500 mt-0.5">{subtitle}</p>
      )}
    </div>
  );
}

export function CardDescription({ children, className = '' }) {
  return (
    <p className={`text-sm text-slate-500 mt-1 ${className}`}>
      {children}
    </p>
  );
}

export function CardContent({ children, className = '', noPadding = false }) {
  return (
    <div className={noPadding ? className : `px-6 py-4 ${className}`}>
      {children}
    </div>
  );
}

export function CardFooter({ children, className = '' }) {
  return (
    <div className={`px-6 py-4 border-t border-slate-100 bg-slate-50/50 rounded-b-2xl ${className}`}>
      {children}
    </div>
  );
}

export function CardSkeleton({ lines = 3, className = '' }) {
  return (
    <Card className={className}>
      <CardHeader>
        <div className="skeleton h-5 w-32"></div>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {Array.from({ length: lines }).map((_, i) => (
            <div key={i} className="skeleton h-4" style={{ width: `${85 - i * 15}%` }}></div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

export default Card;
