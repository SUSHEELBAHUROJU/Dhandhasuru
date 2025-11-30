import { forwardRef, useState } from 'react';
import { Eye, EyeOff, Search, X } from 'lucide-react';

const Input = forwardRef(({ 
  label,
  error,
  helperText,
  leftIcon: LeftIcon,
  rightIcon: RightIcon,
  className = '',
  containerClassName = '',
  size = 'md',
  variant = 'default',
  required = false,
  ...props 
}, ref) => {
  const sizeClasses = {
    sm: 'px-3 py-2 text-sm',
    md: 'px-4 py-3 text-sm',
    lg: 'px-4 py-3.5 text-base',
  };

  const variantClasses = {
    default: 'bg-white border-slate-200 focus:border-orange-500 focus:ring-orange-500/20',
    filled: 'bg-slate-50 border-transparent focus:bg-white focus:border-orange-500 focus:ring-orange-500/20',
  };

  return (
    <div className={containerClassName}>
      {label && (
        <label className="block text-sm font-semibold text-slate-700 mb-2">
          {label}
          {required && <span className="text-red-500 ml-1">*</span>}
        </label>
      )}
      <div className="relative">
        {LeftIcon && (
          <div className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none">
            <LeftIcon size={18} />
          </div>
        )}
        <input
          ref={ref}
          className={`
            w-full border rounded-xl
            text-slate-900 placeholder:text-slate-400
            transition-all duration-200
            focus:outline-none focus:ring-4
            disabled:bg-slate-50 disabled:text-slate-400 disabled:cursor-not-allowed
            ${error ? 'border-red-400 focus:border-red-500 focus:ring-red-500/20' : variantClasses[variant]}
            ${LeftIcon ? 'pl-11' : ''}
            ${RightIcon ? 'pr-11' : ''}
            ${sizeClasses[size]}
            ${className}
          `}
          {...props}
        />
        {RightIcon && (
          <div className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400">
            <RightIcon size={18} />
          </div>
        )}
      </div>
      {(error || helperText) && (
        <p className={`mt-1.5 text-xs ${error ? 'text-red-500' : 'text-slate-500'}`}>
          {error || helperText}
        </p>
      )}
    </div>
  );
});

Input.displayName = 'Input';

export default Input;

export const PasswordInput = forwardRef(({ label, ...props }, ref) => {
  const [show, setShow] = useState(false);

  return (
    <div className={props.containerClassName}>
      {label && (
        <label className="block text-sm font-semibold text-slate-700 mb-2">
          {label}
          {props.required && <span className="text-red-500 ml-1">*</span>}
        </label>
      )}
      <div className="relative">
        <input
          ref={ref}
          type={show ? 'text' : 'password'}
          className={`
            w-full px-4 py-3 pr-11 border rounded-xl text-sm
            text-slate-900 placeholder:text-slate-400
            transition-all duration-200
            focus:outline-none focus:ring-4
            ${props.error ? 'border-red-400 focus:border-red-500 focus:ring-red-500/20' : 'border-slate-200 focus:border-orange-500 focus:ring-orange-500/20'}
            ${props.className || ''}
          `}
          {...props}
        />
        <button
          type="button"
          onClick={() => setShow(!show)}
          className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors"
        >
          {show ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
      {(props.error || props.helperText) && (
        <p className={`mt-1.5 text-xs ${props.error ? 'text-red-500' : 'text-slate-500'}`}>
          {props.error || props.helperText}
        </p>
      )}
    </div>
  );
});

PasswordInput.displayName = 'PasswordInput';

export const SearchInput = forwardRef(({ 
  value,
  onChange,
  onClear,
  placeholder = 'Search...',
  className = '',
  ...props 
}, ref) => {
  return (
    <div className={`relative ${className}`}>
      <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
      <input
        ref={ref}
        type="text"
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        className="
          w-full pl-11 pr-10 py-2.5 border border-slate-200 rounded-xl text-sm
          text-slate-900 placeholder:text-slate-400
          transition-all duration-200
          focus:outline-none focus:border-orange-500 focus:ring-4 focus:ring-orange-500/20
        "
        {...props}
      />
      {value && (
        <button
          type="button"
          onClick={onClear}
          className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors"
        >
          <X size={16} />
        </button>
      )}
    </div>
  );
});

SearchInput.displayName = 'SearchInput';

export function Textarea({
  label,
  error,
  helperText,
  rows = 4,
  className = '',
  containerClassName = '',
  required = false,
  ...props
}) {
  return (
    <div className={containerClassName}>
      {label && (
        <label className="block text-sm font-semibold text-slate-700 mb-2">
          {label}
          {required && <span className="text-red-500 ml-1">*</span>}
        </label>
      )}
      <textarea
        rows={rows}
        className={`
          w-full px-4 py-3 border rounded-xl text-sm
          text-slate-900 placeholder:text-slate-400
          transition-all duration-200 resize-none
          focus:outline-none focus:ring-4
          ${error ? 'border-red-400 focus:border-red-500 focus:ring-red-500/20' : 'border-slate-200 focus:border-orange-500 focus:ring-orange-500/20'}
          ${className}
        `}
        {...props}
      />
      {(error || helperText) && (
        <p className={`mt-1.5 text-xs ${error ? 'text-red-500' : 'text-slate-500'}`}>
          {error || helperText}
        </p>
      )}
    </div>
  );
}

export function Select({
  label,
  error,
  helperText,
  options = [],
  className = '',
  containerClassName = '',
  required = false,
  placeholder = 'Select an option',
  ...props
}) {
  return (
    <div className={containerClassName}>
      {label && (
        <label className="block text-sm font-semibold text-slate-700 mb-2">
          {label}
          {required && <span className="text-red-500 ml-1">*</span>}
        </label>
      )}
      <select
        className={`
          w-full px-4 py-3 border rounded-xl text-sm appearance-none
          text-slate-900 bg-white
          transition-all duration-200
          focus:outline-none focus:ring-4
          bg-[url('data:image/svg+xml;charset=US-ASCII,<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="%2364748b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg>')] 
          bg-no-repeat bg-[right_12px_center] bg-[length:18px]
          ${error ? 'border-red-400 focus:border-red-500 focus:ring-red-500/20' : 'border-slate-200 focus:border-orange-500 focus:ring-orange-500/20'}
          ${className}
        `}
        {...props}
      >
        <option value="" disabled>{placeholder}</option>
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      {(error || helperText) && (
        <p className={`mt-1.5 text-xs ${error ? 'text-red-500' : 'text-slate-500'}`}>
          {error || helperText}
        </p>
      )}
    </div>
  );
}
