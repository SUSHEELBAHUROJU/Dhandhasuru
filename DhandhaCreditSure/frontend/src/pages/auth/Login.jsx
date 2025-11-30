import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { Building2, Mail, Lock, ArrowRight, AlertCircle } from 'lucide-react';
import Button from '../../components/Button';
import Input, { PasswordInput } from '../../components/Input';
import Alert from '../../components/Alert';
import { parseApiError } from '../../utils/errorUtils';

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const user = await login(email, password);
      const role = user.role?.toLowerCase() || 'retailer';
      navigate(`/${role}`);
    } catch (err) {
      setError(parseApiError(err));
    } finally {
      setLoading(false);
    }
  };

  const demoAccounts = [
    { role: 'Retailer', email: 'retailer@demo.com' },
    { role: 'Supplier', email: 'supplier@demo.com' },
    { role: 'Fintech', email: 'fintech@demo.com' },
    { role: 'Admin', email: 'admin@demo.com' },
  ];

  const handleDemoLogin = (demoEmail) => {
    setEmail(demoEmail);
    setPassword('demo123');
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-primary-50 via-white to-primary-50/30 flex items-center justify-center p-4">
      <div className="max-w-md w-full">
        <Link to="/" className="flex items-center justify-center gap-2 mb-8">
          <div className="w-10 h-10 bg-gradient-to-br from-orange-500 to-orange-400 rounded-xl flex items-center justify-center">
            <Building2 className="w-6 h-6 text-white" />
          </div>
          <span className="text-2xl font-bold text-neutral-heading">DhandhaSuruu</span>
        </Link>

        <div className="bg-white rounded-3xl shadow-xl p-8 border border-gray-100">
          <div className="text-center mb-8">
            <h1 className="text-2xl font-bold text-neutral-heading">Welcome back</h1>
            <p className="text-neutral-body mt-2">Sign in to your account to continue</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            {error && (
              <Alert variant="error" onDismiss={() => setError('')}>
                {error}
              </Alert>
            )}

            <Input
              label="Email Address"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.com"
              leftIcon={Mail}
              autoComplete="email"
              required
            />

            <PasswordInput
              label="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              autoComplete="current-password"
              required
            />

            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" className="w-4 h-4 rounded border-gray-300 text-primary-500 focus:ring-primary-500" />
                <span className="text-sm text-neutral-body">Remember me</span>
              </label>
              <a href="#" className="text-sm font-medium text-orange-500 hover:text-orange-600">
                Forgot password?
              </a>
            </div>

            <Button type="submit" loading={loading} className="w-full" size="lg">
              Sign In
              <ArrowRight size={18} />
            </Button>
          </form>

          <div className="mt-6 text-center">
            <p className="text-sm text-neutral-body">
              Don't have an account?{' '}
              <Link to="/register" className="text-orange-500 hover:text-orange-600 font-semibold">
                Create account
              </Link>
            </p>
          </div>
        </div>

        <div className="mt-6 bg-white/80 backdrop-blur rounded-2xl p-5 border border-gray-100">
          <p className="text-xs font-medium text-neutral-body text-center mb-4">Quick Demo Access</p>
          <div className="grid grid-cols-2 gap-2">
            {demoAccounts.map((account) => (
              <button
                key={account.role}
                onClick={() => handleDemoLogin(account.email)}
                className="bg-gray-50 hover:bg-primary-50 border border-gray-100 hover:border-primary-200 p-3 rounded-xl text-left transition-all duration-200 group"
              >
                <p className="text-sm font-semibold text-neutral-heading group-hover:text-primary-600">{account.role}</p>
                <p className="text-xs text-neutral-light truncate">{account.email}</p>
              </button>
            ))}
          </div>
          <p className="text-xs text-neutral-light text-center mt-3">Password: demo123</p>
        </div>
      </div>
    </div>
  );
}
