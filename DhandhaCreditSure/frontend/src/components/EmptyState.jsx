import { FileText, Search, Users, CreditCard, Shield, Bell, Package } from 'lucide-react';
import Button from './Button';

const iconMap = {
  default: FileText,
  search: Search,
  users: Users,
  credit: CreditCard,
  guarantee: Shield,
  notifications: Bell,
  invoice: FileText,
  package: Package,
};

export default function EmptyState({
  icon = 'default',
  title = 'No data found',
  description = 'There is nothing to display here yet.',
  action,
  actionLabel,
  onAction,
  className = '',
  size = 'md',
}) {
  const Icon = typeof icon === 'string' ? (iconMap[icon] || FileText) : icon;
  
  const sizeClasses = {
    sm: { wrapper: 'py-8', icon: 'w-12 h-12', iconSize: 24 },
    md: { wrapper: 'py-12', icon: 'w-16 h-16', iconSize: 32 },
    lg: { wrapper: 'py-16', icon: 'w-20 h-20', iconSize: 40 },
  };

  const config = sizeClasses[size] || sizeClasses.md;

  return (
    <div className={`flex flex-col items-center justify-center text-center ${config.wrapper} ${className}`}>
      <div className={`${config.icon} bg-gradient-to-br from-slate-100 to-slate-50 rounded-2xl flex items-center justify-center mb-4`}>
        <Icon size={config.iconSize} className="text-slate-400" strokeWidth={1.5} />
      </div>
      <h3 className="text-lg font-semibold text-slate-900 mb-1">{title}</h3>
      <p className="text-sm text-slate-500 max-w-sm">{description}</p>
      {(action || (actionLabel && onAction)) && (
        <div className="mt-5">
          {action || (
            <Button onClick={onAction} size="sm">
              {actionLabel}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

export function NoResults({ query, onClear }) {
  return (
    <EmptyState
      icon="search"
      title="No results found"
      description={query ? `No results for "${query}". Try adjusting your search.` : 'Try adjusting your filters or search terms.'}
      actionLabel={query ? 'Clear search' : undefined}
      onAction={onClear}
      size="sm"
    />
  );
}
