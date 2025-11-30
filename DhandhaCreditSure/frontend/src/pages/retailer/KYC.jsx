import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import Button from '../../components/Button';
import StatusBadge from '../../components/StatusBadge';
import { kycApi } from '../../api/client';
import { CheckCircle2, XCircle, Clock, FileText, Building2, CreditCard, MapPin } from 'lucide-react';
import { parseApiError } from '../../utils/errorUtils';

export default function RetailerKYC() {
  const [step, setStep] = useState('loading');
  const [kycStatus, setKycStatus] = useState(null);
  const [retailerProfile, setRetailerProfile] = useState(null);
  
  const [onboardData, setOnboardData] = useState({
    business_name: '',
    address: '',
    city: '',
    state: '',
    pincode: '',
  });
  
  const [kycData, setKycData] = useState({
    pan: '',
    gst: '',
    bank_account_number: '',
    bank_ifsc: '',
    bank_name: '',
  });
  
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    loadKycStatus();
  }, []);

  const loadKycStatus = async () => {
    try {
      const response = await kycApi.getDetails();
      setRetailerProfile(response.data);
      setKycStatus(response.data.kyc_status);
      setStep(response.data.kyc_status === 'pending' ? 'kyc_form' : 'status');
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

  const handleKycChange = (e) => {
    const value = e.target.name === 'pan' || e.target.name === 'gst' || e.target.name === 'bank_ifsc'
      ? e.target.value.toUpperCase()
      : e.target.value;
    setKycData({ ...kycData, [e.target.name]: value });
  };

  const handleOnboardSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);

    try {
      const response = await kycApi.onboard(onboardData);
      setRetailerProfile(response.data);
      setStep('kyc_form');
    } catch (error) {
      setError(parseApiError(error));
    } finally {
      setSubmitting(false);
    }
  };

  const handleKycSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);

    try {
      const response = await kycApi.submitKyc(kycData);
      setRetailerProfile(response.data);
      setKycStatus(response.data.kyc_status);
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
        return <Clock className="text-yellow-600" size={48} />;
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-orange-600"></div>
      </div>
    );
  }

  if (step === 'onboard') {
    return (
      <div className="max-w-2xl mx-auto">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900">Business Registration</h1>
          <p className="text-gray-600 mt-1">Step 1: Register your business to get started</p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Building2 size={20} />
              Business Details
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleOnboardSubmit} className="space-y-5">
              {error && (
                <div className="bg-red-50 text-red-600 px-4 py-3 rounded-lg text-sm">
                  {error}
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Business Name *
                </label>
                <input
                  type="text"
                  name="business_name"
                  value={onboardData.business_name}
                  onChange={handleOnboardChange}
                  className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none"
                  placeholder="Your Business Name"
                  required
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Business Address
                </label>
                <textarea
                  name="address"
                  value={onboardData.address}
                  onChange={handleOnboardChange}
                  className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none"
                  placeholder="Enter your complete business address"
                  rows={3}
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    City
                  </label>
                  <input
                    type="text"
                    name="city"
                    value={onboardData.city}
                    onChange={handleOnboardChange}
                    className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none"
                    placeholder="City"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    State
                  </label>
                  <input
                    type="text"
                    name="state"
                    value={onboardData.state}
                    onChange={handleOnboardChange}
                    className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none"
                    placeholder="State"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Pincode
                  </label>
                  <input
                    type="text"
                    name="pincode"
                    value={onboardData.pincode}
                    onChange={handleOnboardChange}
                    className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none"
                    placeholder="123456"
                    pattern="[1-9][0-9]{5}"
                    maxLength={6}
                  />
                </div>
              </div>

              <div className="pt-4">
                <Button type="submit" loading={submitting} className="w-full">
                  Continue to KYC
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (step === 'kyc_form' || (kycStatus === 'rejected')) {
    return (
      <div className="max-w-2xl mx-auto">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900">KYC Verification</h1>
          <p className="text-gray-600 mt-1">Step 2: Complete your KYC to access credit facilities</p>
        </div>

        {kycStatus === 'rejected' && retailerProfile?.kyc_rejection_reason && (
          <div className="mb-6 bg-red-50 border border-red-200 rounded-xl p-4">
            <div className="flex items-start gap-3">
              <XCircle className="text-red-600 flex-shrink-0 mt-0.5" size={20} />
              <div>
                <p className="font-medium text-red-800">Previous submission was rejected</p>
                <p className="text-sm text-red-600 mt-1">{retailerProfile.kyc_rejection_reason}</p>
              </div>
            </div>
          </div>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileText size={20} />
              KYC Documents
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleKycSubmit} className="space-y-5">
              {error && (
                <div className="bg-red-50 text-red-600 px-4 py-3 rounded-lg text-sm">
                  {error}
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    PAN Number *
                  </label>
                  <input
                    type="text"
                    name="pan"
                    value={kycData.pan}
                    onChange={handleKycChange}
                    className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none uppercase"
                    placeholder="ABCDE1234F"
                    pattern="[A-Z]{5}[0-9]{4}[A-Z]{1}"
                    maxLength={10}
                    required
                  />
                  <p className="text-xs text-gray-500 mt-1">Format: ABCDE1234F</p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    GST Number *
                  </label>
                  <input
                    type="text"
                    name="gst"
                    value={kycData.gst}
                    onChange={handleKycChange}
                    className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none uppercase"
                    placeholder="22ABCDE1234F1Z5"
                    pattern="[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}"
                    maxLength={15}
                    required
                  />
                  <p className="text-xs text-gray-500 mt-1">Format: 22ABCDE1234F1Z5</p>
                </div>
              </div>

              <div className="border-t pt-5 mt-5">
                <h3 className="text-sm font-medium text-gray-900 mb-4 flex items-center gap-2">
                  <CreditCard size={16} />
                  Bank Account Details
                </h3>
                
                <div className="space-y-5">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Bank Name *
                    </label>
                    <input
                      type="text"
                      name="bank_name"
                      value={kycData.bank_name}
                      onChange={handleKycChange}
                      className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none"
                      placeholder="State Bank of India"
                      required
                    />
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-2">
                        Account Number *
                      </label>
                      <input
                        type="text"
                        name="bank_account_number"
                        value={kycData.bank_account_number}
                        onChange={handleKycChange}
                        className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none"
                        placeholder="Enter account number"
                        minLength={9}
                        maxLength={18}
                        required
                      />
                    </div>

                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-2">
                        IFSC Code *
                      </label>
                      <input
                        type="text"
                        name="bank_ifsc"
                        value={kycData.bank_ifsc}
                        onChange={handleKycChange}
                        className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500 focus:border-orange-500 outline-none uppercase"
                        placeholder="SBIN0001234"
                        pattern="[A-Z]{4}0[A-Z0-9]{6}"
                        maxLength={11}
                        required
                      />
                      <p className="text-xs text-gray-500 mt-1">Format: SBIN0001234</p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="pt-4">
                <Button type="submit" loading={submitting} className="w-full">
                  Submit KYC Application
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (step === 'status' && retailerProfile) {
    return (
      <div className="max-w-2xl mx-auto">
        <Card>
          <CardContent className="py-12 text-center">
            {getStatusIcon(kycStatus)}
            <h2 className="text-2xl font-bold text-gray-900 mt-4">
              KYC {kycStatus === 'approved' ? 'Verified' : kycStatus === 'submitted' ? 'Under Review' : 'Pending'}
            </h2>
            <p className="text-gray-600 mt-2">
              {kycStatus === 'approved'
                ? 'Your KYC verification is complete. You can now access credit facilities.'
                : kycStatus === 'submitted'
                ? 'Your KYC documents are being verified. This usually takes 1-2 business days.'
                : 'Please complete your KYC verification to access credit facilities.'}
            </p>
            
            <div className="mt-8 bg-gray-50 rounded-xl p-6 text-left">
              <h3 className="font-medium text-gray-900 mb-4">Business Details</h3>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-gray-500">Business Name</p>
                  <p className="font-medium">{retailerProfile.business_name}</p>
                </div>
                <div>
                  <p className="text-gray-500">Status</p>
                  <StatusBadge status={kycStatus} />
                </div>
                {retailerProfile.pan && (
                  <div>
                    <p className="text-gray-500">PAN Number</p>
                    <p className="font-medium">{retailerProfile.pan}</p>
                  </div>
                )}
                {retailerProfile.gst && (
                  <div>
                    <p className="text-gray-500">GST Number</p>
                    <p className="font-medium">{retailerProfile.gst}</p>
                  </div>
                )}
                {retailerProfile.city && (
                  <div>
                    <p className="text-gray-500">Location</p>
                    <p className="font-medium">{retailerProfile.city}{retailerProfile.state ? `, ${retailerProfile.state}` : ''}</p>
                  </div>
                )}
                <div>
                  <p className="text-gray-500">Registered On</p>
                  <p className="font-medium">
                    {new Date(retailerProfile.created_at).toLocaleDateString('en-IN')}
                  </p>
                </div>
              </div>
            </div>
            
            {kycStatus === 'approved' && retailerProfile.kyc_verified_at && (
              <p className="text-sm text-green-600 mt-4">
                Verified on {new Date(retailerProfile.kyc_verified_at).toLocaleDateString('en-IN')}
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="flex items-center justify-center h-64">
      <p className="text-gray-600">Loading...</p>
    </div>
  );
}
