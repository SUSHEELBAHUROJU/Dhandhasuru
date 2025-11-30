import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/Card';
import Button from '../../components/Button';
import StatusBadge from '../../components/StatusBadge';
import { kycApi } from '../../api/client';
import { CheckCircle2, XCircle, Clock, FileText, Building2, Search, Filter, Eye, X } from 'lucide-react';
import { parseApiError } from '../../utils/errorUtils';

export default function AdminKYC() {
  const [retailers, setRetailers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('submitted');
  const [selectedRetailer, setSelectedRetailer] = useState(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    loadRetailers();
  }, [filter]);

  const loadRetailers = async () => {
    setLoading(true);
    try {
      const params = filter !== 'all' ? { kyc_status: filter } : {};
      const response = await kycApi.getRetailers(params);
      setRetailers(response.data || []);
    } catch (error) {
      console.error('Error loading retailers:', error);
      setError('Failed to load KYC requests');
    } finally {
      setLoading(false);
    }
  };

  const handleViewDetails = async (retailerId) => {
    try {
      const response = await kycApi.getRetailer(retailerId);
      setSelectedRetailer(response.data);
    } catch (error) {
      console.error('Error loading retailer details:', error);
    }
  };

  const handleApprove = async (retailerId) => {
    setActionLoading(true);
    try {
      await kycApi.approveRetailer(retailerId);
      setSelectedRetailer(null);
      loadRetailers();
    } catch (error) {
      console.error('Error approving KYC:', error);
      setError(parseApiError(error));
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async () => {
    if (!rejectReason.trim()) {
      setError('Please provide a rejection reason');
      return;
    }
    
    setActionLoading(true);
    try {
      await kycApi.rejectRetailer(selectedRetailer.id, rejectReason);
      setSelectedRetailer(null);
      setShowRejectModal(false);
      setRejectReason('');
      loadRetailers();
    } catch (error) {
      console.error('Error rejecting KYC:', error);
      setError(parseApiError(error));
    } finally {
      setActionLoading(false);
    }
  };

  const getStatusBadgeColor = (status) => {
    switch (status) {
      case 'approved': return 'bg-green-100 text-green-700';
      case 'rejected': return 'bg-red-100 text-red-700';
      case 'documents_submitted': 
      case 'under_review': return 'bg-amber-100 text-amber-700';
      case 'pending': return 'bg-blue-100 text-blue-700';
      case 'additional_docs_required': return 'bg-orange-100 text-orange-700';
      default: return 'bg-gray-100 text-gray-700';
    }
  };

  const formatStatus = (status) => {
    const statusLabels = {
      'pending': 'Pending',
      'documents_submitted': 'Pending Review',
      'under_review': 'Under Review',
      'approved': 'Approved',
      'rejected': 'Rejected',
      'additional_docs_required': 'Docs Required'
    };
    return statusLabels[status] || status;
  };

  const filterOptions = [
    { value: 'documents_submitted', label: 'Pending Review', icon: Clock },
    { value: 'approved', label: 'Approved', icon: CheckCircle2 },
    { value: 'rejected', label: 'Rejected', icon: XCircle },
    { value: 'all', label: 'All', icon: Filter },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-purple-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">KYC Management</h1>
          <p className="text-gray-600 mt-1">Review and approve retailer KYC submissions</p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {filterOptions.map((option) => (
          <button
            key={option.value}
            onClick={() => setFilter(option.value)}
            className={`flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium transition-all ${
              filter === option.value
                ? 'bg-purple-500 text-white'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            <option.icon size={16} />
            {option.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="bg-red-50 text-red-600 px-4 py-3 rounded-lg text-sm flex items-center gap-2">
          <XCircle size={18} />
          {error}
          <button onClick={() => setError('')} className="ml-auto text-red-400 hover:text-red-600">
            <X size={18} />
          </button>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileText size={20} />
            KYC Requests ({retailers.length})
          </CardTitle>
        </CardHeader>
        <CardContent>
          {retailers.length === 0 ? (
            <div className="text-center py-12">
              <div className="w-16 h-16 mx-auto bg-gray-100 rounded-xl flex items-center justify-center mb-4">
                <FileText className="w-8 h-8 text-gray-400" />
              </div>
              <p className="text-gray-600 font-medium">No KYC requests found</p>
              <p className="text-gray-500 text-sm mt-1">
                {filter === 'submitted' ? 'No pending KYC submissions to review' : `No ${filter} KYC requests`}
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-100">
                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-600">Business</th>
                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-600">PAN</th>
                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-600">GST</th>
                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-600">Location</th>
                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-600">Status</th>
                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-600">Submitted</th>
                    <th className="text-right py-3 px-4 text-sm font-semibold text-gray-600">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {retailers.map((retailer) => (
                    <tr key={retailer.id} className="border-b border-gray-50 hover:bg-gray-50 transition-colors">
                      <td className="py-4 px-4">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center">
                            <Building2 className="w-5 h-5 text-purple-600" />
                          </div>
                          <div>
                            <p className="font-medium text-gray-900">{retailer.business_name}</p>
                            <p className="text-sm text-gray-500">ID: {retailer.id}</p>
                          </div>
                        </div>
                      </td>
                      <td className="py-4 px-4 text-sm text-gray-700">{retailer.pan || '-'}</td>
                      <td className="py-4 px-4 text-sm text-gray-700">{retailer.gst || '-'}</td>
                      <td className="py-4 px-4 text-sm text-gray-700">
                        {retailer.city || retailer.state ? `${retailer.city || ''} ${retailer.state || ''}`.trim() : '-'}
                      </td>
                      <td className="py-4 px-4">
                        <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium ${getStatusBadgeColor(retailer.kyc_status)}`}>
                          {formatStatus(retailer.kyc_status)}
                        </span>
                      </td>
                      <td className="py-4 px-4 text-sm text-gray-700">
                        {new Date(retailer.created_at).toLocaleDateString('en-IN')}
                      </td>
                      <td className="py-4 px-4 text-right">
                        <button
                          onClick={() => handleViewDetails(retailer.id)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-purple-600 hover:text-purple-700 hover:bg-purple-50 rounded-lg transition-colors"
                        >
                          <Eye size={16} />
                          View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {selectedRetailer && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
            <div className="p-6 border-b border-gray-100 flex items-center justify-between">
              <h2 className="text-xl font-bold text-gray-900">KYC Details</h2>
              <button
                onClick={() => setSelectedRetailer(null)}
                className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
              >
                <X size={20} />
              </button>
            </div>
            
            <div className="p-6 space-y-6">
              <div className="flex items-start gap-4">
                <div className="w-16 h-16 bg-purple-100 rounded-xl flex items-center justify-center">
                  <Building2 className="w-8 h-8 text-purple-600" />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-gray-900">{selectedRetailer.business_name}</h3>
                  <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium mt-1 ${getStatusBadgeColor(selectedRetailer.kyc_status)}`}>
                    {formatStatus(selectedRetailer.kyc_status)}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="bg-gray-50 rounded-xl p-4">
                  <p className="text-sm text-gray-500">PAN Number</p>
                  <p className="font-medium text-gray-900 mt-1">{selectedRetailer.pan || 'Not provided'}</p>
                </div>
                <div className="bg-gray-50 rounded-xl p-4">
                  <p className="text-sm text-gray-500">GST Number</p>
                  <p className="font-medium text-gray-900 mt-1">{selectedRetailer.gst || 'Not provided'}</p>
                </div>
                <div className="bg-gray-50 rounded-xl p-4">
                  <p className="text-sm text-gray-500">Bank Name</p>
                  <p className="font-medium text-gray-900 mt-1">{selectedRetailer.bank_name || 'Not provided'}</p>
                </div>
                <div className="bg-gray-50 rounded-xl p-4">
                  <p className="text-sm text-gray-500">Bank Account</p>
                  <p className="font-medium text-gray-900 mt-1">{selectedRetailer.bank_account_number || 'Not provided'}</p>
                </div>
                <div className="bg-gray-50 rounded-xl p-4">
                  <p className="text-sm text-gray-500">IFSC Code</p>
                  <p className="font-medium text-gray-900 mt-1">{selectedRetailer.bank_ifsc || 'Not provided'}</p>
                </div>
                <div className="bg-gray-50 rounded-xl p-4">
                  <p className="text-sm text-gray-500">Location</p>
                  <p className="font-medium text-gray-900 mt-1">
                    {selectedRetailer.city || selectedRetailer.state 
                      ? `${selectedRetailer.city || ''} ${selectedRetailer.state || ''}`.trim()
                      : 'Not provided'}
                  </p>
                </div>
              </div>

              {selectedRetailer.address && (
                <div className="bg-gray-50 rounded-xl p-4">
                  <p className="text-sm text-gray-500">Business Address</p>
                  <p className="font-medium text-gray-900 mt-1">{selectedRetailer.address}</p>
                </div>
              )}

              {selectedRetailer.kyc_rejection_reason && (
                <div className="bg-red-50 rounded-xl p-4">
                  <p className="text-sm text-red-600 font-medium">Previous Rejection Reason</p>
                  <p className="text-red-700 mt-1">{selectedRetailer.kyc_rejection_reason}</p>
                </div>
              )}

              {(selectedRetailer.kyc_status === 'documents_submitted' || selectedRetailer.kyc_status === 'under_review') && (
                <div className="flex gap-3 pt-4">
                  <Button
                    onClick={() => handleApprove(selectedRetailer.id)}
                    loading={actionLoading}
                    className="flex-1"
                    variant="success"
                  >
                    <CheckCircle2 size={18} />
                    Approve KYC
                  </Button>
                  <Button
                    onClick={() => setShowRejectModal(true)}
                    variant="danger"
                    className="flex-1"
                    disabled={actionLoading}
                  >
                    <XCircle size={18} />
                    Reject KYC
                  </Button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {showRejectModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-md w-full p-6">
            <h3 className="text-lg font-bold text-gray-900 mb-4">Reject KYC</h3>
            <p className="text-gray-600 mb-4">Please provide a reason for rejecting this KYC application.</p>
            
            <textarea
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-red-500 focus:border-red-500 outline-none"
              placeholder="Enter rejection reason..."
              rows={4}
            />
            
            <div className="flex gap-3 mt-4">
              <Button
                onClick={() => {
                  setShowRejectModal(false);
                  setRejectReason('');
                }}
                variant="secondary"
                className="flex-1"
                disabled={actionLoading}
              >
                Cancel
              </Button>
              <Button
                onClick={handleReject}
                loading={actionLoading}
                variant="danger"
                className="flex-1"
              >
                Confirm Reject
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
