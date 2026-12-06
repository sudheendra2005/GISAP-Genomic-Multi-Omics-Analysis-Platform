import React from 'react';
import { Building2 } from 'lucide-react';

interface TenantSwitcherProps {
  currentTenant: string;
  onTenantChange: (tenant: string) => void;
}

export const TenantSwitcher: React.FC<TenantSwitcherProps> = ({ currentTenant, onTenantChange }) => {
  const tenants = [
    { id: 'ssit-tumakuru', label: 'SSIT Tumakuru (Sri Siddhartha Institute)' },
    { id: 'gisap-research', label: 'GISAP Central Research Lab' },
    { id: 'oncology-consortium', label: 'Clinical Oncology Consortium' },
  ];

  return (
    <div className="tenant-switcher">
      <Building2 size={17} aria-hidden="true" />
      <label className="tenant-switcher__label" htmlFor="active-tenant">Active tenant</label>
      <select
        id="active-tenant"
        className="pixel-control tenant-switcher__select"
        value={currentTenant}
        onChange={(e) => onTenantChange(e.target.value)}
      >
        {tenants.map((t) => (
          <option key={t.id} value={t.id}>{t.label}</option>
        ))}
      </select>
    </div>
  );
};
