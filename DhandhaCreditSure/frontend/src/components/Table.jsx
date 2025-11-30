import EmptyState from './EmptyState';
import { TableSkeleton } from './LoadingState';

export function Table({ 
  children, 
  className = '',
}) {
  return (
    <div className={`overflow-x-auto ${className}`}>
      <table className="w-full">
        {children}
      </table>
    </div>
  );
}

export function TableHeader({ children, className = '' }) {
  return (
    <thead className={`bg-slate-50/80 ${className}`}>
      {children}
    </thead>
  );
}

export function TableBody({ children, className = '' }) {
  return (
    <tbody className={`divide-y divide-slate-100 ${className}`}>
      {children}
    </tbody>
  );
}

export function TableRow({ 
  children, 
  className = '', 
  onClick,
  hoverable = true,
  selected = false,
}) {
  return (
    <tr 
      className={`
        ${hoverable ? 'hover:bg-slate-50/80 transition-colors' : ''}
        ${selected ? 'bg-orange-50' : ''}
        ${onClick ? 'cursor-pointer' : ''}
        ${className}
      `}
      onClick={onClick}
    >
      {children}
    </tr>
  );
}

export function TableHead({ 
  children, 
  className = '',
  align = 'left',
  sortable = false,
  sorted = null,
  onSort,
}) {
  const alignClass = {
    left: 'text-left',
    center: 'text-center',
    right: 'text-right',
  }[align];

  return (
    <th 
      className={`
        px-6 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider
        ${alignClass}
        ${sortable ? 'cursor-pointer select-none hover:text-slate-700' : ''}
        ${className}
      `}
      onClick={sortable ? onSort : undefined}
    >
      <span className="inline-flex items-center gap-1">
        {children}
        {sortable && sorted !== null && (
          <span className="text-orange-500">
            {sorted === 'asc' ? '↑' : '↓'}
          </span>
        )}
      </span>
    </th>
  );
}

export function TableCell({ 
  children, 
  className = '',
  align = 'left',
  highlight = false,
}) {
  const alignClass = {
    left: 'text-left',
    center: 'text-center',
    right: 'text-right',
  }[align];

  return (
    <td className={`
      px-6 py-4 text-sm
      ${highlight ? 'font-semibold text-slate-900' : 'text-slate-600'}
      ${alignClass}
      ${className}
    `}>
      {children}
    </td>
  );
}

export function DataTable({
  columns,
  data,
  loading = false,
  emptyState,
  onRowClick,
  keyField = 'id',
  className = '',
}) {
  if (loading) {
    return <TableSkeleton rows={5} columns={columns.length} className={className} />;
  }

  if (!data || data.length === 0) {
    return emptyState || (
      <EmptyState
        title="No data found"
        description="There are no records to display."
        size="md"
      />
    );
  }

  return (
    <Table className={className}>
      <TableHeader>
        <TableRow hoverable={false}>
          {columns.map((col, i) => (
            <TableHead 
              key={i} 
              align={col.align}
              sortable={col.sortable}
            >
              {col.header}
            </TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {data.map((row) => (
          <TableRow 
            key={row[keyField]} 
            onClick={onRowClick ? () => onRowClick(row) : undefined}
          >
            {columns.map((col, i) => (
              <TableCell 
                key={i} 
                align={col.align}
                highlight={col.highlight}
              >
                {col.cell ? col.cell(row) : row[col.accessor]}
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export default Table;
