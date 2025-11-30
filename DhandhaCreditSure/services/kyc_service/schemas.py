from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class RetailerOnboard(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=255)
    pan: Optional[str] = Field(None, pattern=r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$')
    gst: Optional[str] = Field(None, pattern=r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$')
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = Field(None, pattern=r'^[1-9][0-9]{5}$')


class RetailerKYCSubmit(BaseModel):
    pan: str = Field(..., pattern=r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$')
    gst: str = Field(..., pattern=r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$')
    bank_account_number: str = Field(..., min_length=9, max_length=18)
    bank_ifsc: str = Field(..., pattern=r'^[A-Z]{4}0[A-Z0-9]{6}$')
    bank_name: str
    documents: Optional[Dict[str, str]] = None


class RetailerUpdate(BaseModel):
    business_name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None


class RetailerResponse(BaseModel):
    id: int
    user_id: int
    business_name: str
    pan: Optional[str] = None
    gst: Optional[str] = None
    kyc_status: str
    city: Optional[str] = None
    state: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class RetailerDetailResponse(RetailerResponse):
    bank_account_number: Optional[str] = None
    bank_ifsc: Optional[str] = None
    bank_name: Optional[str] = None
    address: Optional[str] = None
    pincode: Optional[str] = None
    kyc_documents: Optional[Dict[str, Any]] = None
    kyc_verified_at: Optional[datetime] = None
    kyc_rejection_reason: Optional[str] = None


class SupplierOnboard(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=255)
    gst: Optional[str] = Field(None, pattern=r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$')
    pan: Optional[str] = Field(None, pattern=r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$')
    bank_account_number: Optional[str] = None
    bank_ifsc: Optional[str] = None
    bank_name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None


class SupplierResponse(BaseModel):
    id: int
    user_id: int
    business_name: str
    gst: Optional[str] = None
    is_verified: int
    city: Optional[str] = None
    state: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class KYCStatusResponse(BaseModel):
    retailer_id: int
    kyc_status: str
    rejection_reason: Optional[str] = None
    verified_at: Optional[datetime] = None


class KYCApproveReject(BaseModel):
    approved: bool
    rejection_reason: Optional[str] = None
