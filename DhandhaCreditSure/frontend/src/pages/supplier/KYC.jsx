import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import Button from '../../components/Button';
import StatusBadge from '../../components/StatusBadge';
import { kycApi } from '../../api/client';
import { CheckCircle2, XCircle, Clock, Building2 } from 'lucide-react';
import { parseApiError } from '../../utils/errorUtils';

export default function SupplierKYC() {
  const [step, setStep] = useState('loading');
  const [kycStatus, setKycStatus] = useState(null);
  const [supplierProfile, setSupplierProfile] = useState(null);
  
  const [onboardData, setOnboardData] = useState({
    business_name: '',
    address: '',
    city: '',
    state: '',
    pincode: '',
  });
  
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    loadKycStatus();
  }, []);

  const loadKycStatus = async () => {
    try {
      const response = await kycApi.getSupplierDetails();
      setSupplierProfile(response.data);
      setKycStatus(response.data.kyc_status || 'pending');
      setStep('status');
    } catch (error) {
      if (error.response?.status === 404) {
        setStep('onboard');
      } else {
        console.error('Error loading KYC:', error);
        setError('Failed to load KYC status');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleOnboardChange = (e) => {
    setOnboardData({ ...onboardData, [e.target.name]: e.target.value });
  };

  const handleOnboardSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);

    try {
      const response = await kycApi.onboardSupplier(onboardData);
      setSupplierProfile(response.data);
      setKycStatus(response.data.kyc_status || 'pending');
      setStep('status');
    } catch (error) {
      setError(parseApiError(error));
    } finally {
      setSubmitting(false);
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'approved':
        return <CheckCircle2 className="text-green-600" size={48} />;
      case 'rejected':
        return <XCircle className="text-red-600" size={48} />;
      default:
        return <Clock className="text-amber-600" size={48} />;
    }
  };

  const getStatusMessage = (status) => {
    switch (status) {
      case 'approved':
        return 'Your business profile is approved! You can now create invoices and use platform guarantees.';
      case 'rejected':
        return 'Your profile was rejected. Please contact support for more information.';
      case 'submitted':
        return 'Your profile is under review. This usually takes 1-2 business days.';
      default:
        return 'Your business profile has been created. An admin will review and approve it shortly.';
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-emerald-600"></div>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-neutral-heading">Supplier Profile</h1>
        <p className="text-neutral-body mt-1">Complete your business profile to start using the platform</p>
      </div>

      {error && (
        <div className="bg-red-50 text-red-600 px-4 py-3 rounded-xl text-sm border border-red-100">
          {error}
        </div>
      )}

      {step === 'onboard' && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Building2 className="text-emerald-600" size={24} />
              Business Information
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleOnboardSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-neutral-heading mb-1">
                  Business Name *
                </label>
                <input
                  type="text"
                  name="business_name"
                  value={onboardData.business_name}
                  onChange={handleOnboardChange}
                  className="w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500"
                  required
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium text-neutral-heading mb-1">
                  Business Address *
                </label>
                <input
                  type="text"
                  name="address"
                  value={onboardData.address}
                  onChange={handleOnboardChange}
                  className="w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500"
                  required
                />
              </div>
              
              <div className="grid grid-cols-3 gap-4">
                <div>
                  <label className="block text-sm font-medium text-neutral-heading mb-1">
                    City *
                  </label>
                  <input
                    type="text"
                    name="city"
                    value={onboardData.city}
                    onChange={handleOnboardChange}
                    className="w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-neutral-heading mb-1">
                    State *
                  </label>
                  <input
                    type="text"
                    name="state"
                    value={onboardData.state}
                    onChange={handleOnboardChange}
                    className="w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-neutral-heading mb-1">
                    Pincode *
                  </label>
                  <input
                    type="text"
                    name="pincode"
                    value={onboardData.pincode}
                    onChange={handleOnboardChange}
                    pattern="[0-9]{6}"
                    maxLength={6}
                    className="w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500"
                    required
                  />
                </div>
              </div>
              
              <Button type="submit" loading={submitting} className="w-full bg-gradient-to-r from-emerald-500 to-emerald-400">
                Create Business Profile
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      {step === 'status' && (
        <Card>
          <CardContent className="py-12 text-center">
            <div className="flex justify-center mb-4">
              {getStatusIcon(kycStatus)}
            </div>
            <h2 className="text-xl font-bold text-neutral-heading mb-2">
              Profile Status: <StatusBadge status={kycStatus} />
            </h2>
            <p className="text-neutral-body max-w-md mx-auto">
              {getStatusMessage(kycStatus)}
            </p>
            {supplierProfile && (
              <div className="mt-8 text-left max-w-md mx-auto bg-gray-50 rounded-xl p-4">
                <h3 className="font-semibold text-neutral-heading mb-2">Business Details</h3>
                <dl className="space-y-1 text-sm">
                  <div className="flex justify-between">
                    <dt className="text-neutral-light">Business Name:</dt>
                    <dd className="text-neutral-heading font-medium">{supplierProfile.business_name}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-neutral-light">Location:</dt>
                    <dd className="text-neutral-heading">{supplierProfile.city}, {supplierProfile.state}</dd>
                  </div>
                </dl>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
