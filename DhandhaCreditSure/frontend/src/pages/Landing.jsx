import { Link } from 'react-router-dom';
import { 
  BookOpen, CreditCard, Bell, RefreshCw, 
  Shield, Users, TrendingUp, Building2,
  ArrowRight, Check
} from 'lucide-react';
import Button from '../components/Button';
import FeatureCard from '../components/FeatureCard';

const features = [
  {
    icon: BookOpen,
    title: 'Digital Khata',
    description: 'Maintain all your business transactions digitally with our smart ledger system',
  },
  {
    icon: CreditCard,
    title: 'Instant Credit',
    description: 'Get approved for business credit based on your transaction history',
  },
  {
    icon: Bell,
    title: 'Smart Reminders',
    description: 'Automated payment reminders and collection tracking system',
  },
  {
    icon: RefreshCw,
    title: 'Real-time Updates',
    description: 'Track payments, dues, and credit status in real-time',
  },
];

const benefits = [
  {
    icon: Shield,
    title: 'For Suppliers',
    description: 'Get guaranteed payments on credit sales. No more bad debts or delayed payments.',
    points: ['Payment guarantees on all credit sales', 'Quick payout on defaults', 'Real-time exposure tracking'],
  },
  {
    icon: Users,
    title: 'For Retailers',
    description: 'Access flexible credit terms to grow your business without cash flow constraints.',
    points: ['Instant credit assessment', 'Flexible payment terms', 'Build credit history'],
  },
  {
    icon: TrendingUp,
    title: 'For NBFCs',
    description: 'Access pre-qualified loan leads with comprehensive risk assessment.',
    points: ['Pre-qualified borrowers', 'Complete risk profiles', 'Automated collections'],
  },
];

const stats = [
  { value: '500+', label: 'Active Businesses' },
  { value: '₹50Cr+', label: 'Credit Processed' },
  { value: '99.5%', label: 'On-time Payments' },
  { value: '<24hrs', label: 'Credit Approval' },
];

export default function Landing() {
  return (
    <div className="min-h-screen bg-white">
      <nav className="fixed top-0 left-0 right-0 z-50 bg-white/80 backdrop-blur-md border-b border-gray-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 bg-gradient-to-br from-primary-500 to-coral-light rounded-lg flex items-center justify-center">
                <Building2 className="w-5 h-5 text-white" />
              </div>
              <span className="text-xl font-bold text-neutral-heading">DhandhaSuruu</span>
            </div>
            
            <div className="hidden md:flex items-center gap-8">
              <a href="#features" className="text-sm font-medium text-neutral-body hover:text-primary-500 transition-colors">Features</a>
              <a href="#how-it-works" className="text-sm font-medium text-neutral-body hover:text-primary-500 transition-colors">How it Works</a>
              <a href="#benefits" className="text-sm font-medium text-neutral-body hover:text-primary-500 transition-colors">Benefits</a>
            </div>
            
            <div className="flex items-center gap-3">
              <Link to="/login">
                <Button variant="ghost" size="sm" className="hidden sm:inline-flex">
                  Sign In
                </Button>
              </Link>
              <Link to="/register">
                <Button size="sm">
                  Get Started
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </nav>

      <section className="pt-32 pb-20 px-4 bg-gradient-to-b from-primary-50/50 to-white">
        <div className="max-w-7xl mx-auto">
          <div className="max-w-3xl">
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold text-neutral-heading leading-tight">
              Secure Credit Access for{' '}
              <span className="text-gradient">Indian Businesses</span>
            </h1>
            <p className="mt-6 text-lg sm:text-xl text-neutral-body leading-relaxed">
              Bridge the trust gap between suppliers and retailers. Get guaranteed payments and flexible credit terms with DhandhaSuruu.
            </p>
            <div className="mt-10 flex flex-wrap gap-4">
              <Link to="/register">
                <Button size="lg" icon={<ArrowRight size={20} />} iconPosition="right">
                  Get Started
                </Button>
              </Link>
              <a href="#how-it-works">
                <Button variant="outline" size="lg">
                  Learn More
                </Button>
              </a>
            </div>
          </div>
        </div>
      </section>

      <section id="features" className="py-20 px-4">
        <div className="max-w-7xl mx-auto">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {features.map((feature) => (
              <FeatureCard key={feature.title} {...feature} />
            ))}
          </div>
        </div>
      </section>

      <section className="py-16 px-4 bg-gradient-to-r from-primary-500 to-coral-light">
        <div className="max-w-7xl mx-auto">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-8">
            {stats.map((stat) => (
              <div key={stat.label} className="text-center">
                <p className="text-3xl sm:text-4xl font-bold text-white">{stat.value}</p>
                <p className="mt-2 text-sm text-white/80">{stat.label}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="how-it-works" className="py-20 px-4 bg-neutral-background">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="text-3xl sm:text-4xl font-bold text-neutral-heading">How It Works</h2>
            <p className="mt-4 text-lg text-neutral-body max-w-2xl mx-auto">
              Simple 4-step process to secure credit for your business
            </p>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
            {[
              { step: 1, title: 'Register & KYC', desc: 'Complete quick registration and verification' },
              { step: 2, title: 'Get Credit Limit', desc: 'Instant credit assessment based on your profile' },
              { step: 3, title: 'Place Orders', desc: 'Buy on credit from verified suppliers' },
              { step: 4, title: 'Pay on Time', desc: 'Build your credit score with timely payments' },
            ].map((item) => (
              <div key={item.step} className="relative">
                <div className="bg-white rounded-2xl p-6 shadow-card h-full">
                  <div className="w-10 h-10 bg-gradient-to-br from-primary-500 to-coral-light rounded-full flex items-center justify-center text-white font-bold mb-4">
                    {item.step}
                  </div>
                  <h3 className="text-lg font-bold text-neutral-heading mb-2">{item.title}</h3>
                  <p className="text-sm text-neutral-body">{item.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="benefits" className="py-20 px-4">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="text-3xl sm:text-4xl font-bold text-neutral-heading">Benefits for Everyone</h2>
            <p className="mt-4 text-lg text-neutral-body max-w-2xl mx-auto">
              Our platform creates value for all stakeholders in the B2B credit ecosystem
            </p>
          </div>
          
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            {benefits.map((benefit) => (
              <div key={benefit.title} className="bg-white rounded-2xl p-8 shadow-card border border-gray-100">
                <div className="w-14 h-14 rounded-xl bg-gradient-to-br from-primary-100 to-primary-50 flex items-center justify-center mb-6">
                  <benefit.icon className="w-7 h-7 text-primary-500" />
                </div>
                <h3 className="text-xl font-bold text-neutral-heading mb-3">{benefit.title}</h3>
                <p className="text-neutral-body mb-6">{benefit.description}</p>
                <ul className="space-y-3">
                  {benefit.points.map((point) => (
                    <li key={point} className="flex items-start gap-3">
                      <div className="w-5 h-5 rounded-full bg-emerald-100 flex items-center justify-center flex-shrink-0 mt-0.5">
                        <Check className="w-3 h-3 text-emerald-600" />
                      </div>
                      <span className="text-sm text-neutral-body">{point}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="py-20 px-4 bg-gradient-to-b from-neutral-background to-white">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-3xl sm:text-4xl font-bold text-neutral-heading mb-6">
            Ready to Transform Your Business Credit?
          </h2>
          <p className="text-lg text-neutral-body mb-10">
            Join hundreds of businesses already using DhandhaSuruu for secure credit transactions.
          </p>
          <div className="flex flex-wrap justify-center gap-4">
            <Link to="/register">
              <Button size="lg" icon={<ArrowRight size={20} />} iconPosition="right">
                Start Free Trial
              </Button>
            </Link>
            <Link to="/login">
              <Button variant="outline" size="lg">
                Sign In
              </Button>
            </Link>
          </div>
        </div>
      </section>

      <footer className="py-12 px-4 bg-neutral-heading text-white">
        <div className="max-w-7xl mx-auto">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-8 mb-12">
            <div className="col-span-2 md:col-span-1">
              <div className="flex items-center gap-2 mb-4">
                <div className="w-8 h-8 bg-gradient-to-br from-primary-500 to-coral-light rounded-lg flex items-center justify-center">
                  <Building2 className="w-5 h-5 text-white" />
                </div>
                <span className="text-lg font-bold">DhandhaSuruu</span>
              </div>
              <p className="text-sm text-gray-400">
                Secure B2B credit platform for Indian businesses.
              </p>
            </div>
            <div>
              <h4 className="font-semibold mb-4">Product</h4>
              <ul className="space-y-2 text-sm text-gray-400">
                <li><a href="#features" className="hover:text-white transition-colors">Features</a></li>
                <li><a href="#how-it-works" className="hover:text-white transition-colors">How it Works</a></li>
                <li><a href="#" className="hover:text-white transition-colors">Pricing</a></li>
              </ul>
            </div>
            <div>
              <h4 className="font-semibold mb-4">Company</h4>
              <ul className="space-y-2 text-sm text-gray-400">
                <li><a href="#" className="hover:text-white transition-colors">About Us</a></li>
                <li><a href="#" className="hover:text-white transition-colors">Careers</a></li>
                <li><a href="#" className="hover:text-white transition-colors">Contact</a></li>
              </ul>
            </div>
            <div>
              <h4 className="font-semibold mb-4">Legal</h4>
              <ul className="space-y-2 text-sm text-gray-400">
                <li><a href="#" className="hover:text-white transition-colors">Privacy Policy</a></li>
                <li><a href="#" className="hover:text-white transition-colors">Terms of Service</a></li>
              </ul>
            </div>
          </div>
          <div className="pt-8 border-t border-gray-800 text-center text-sm text-gray-400">
            <p>&copy; 2024 DhandhaSuruu. All rights reserved.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
