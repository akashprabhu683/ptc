import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Edit2, Package, Plus, Search, Trash2 } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { CategoryItem, ProductCatalogItem } from '@/types';
import { Badge, Button, Card, EmptyState, Input, Select, Skeleton, Textarea } from '@/components/ui';

const AVAILABILITY_BADGE: Record<string, { label: string; tone: 'green' | 'orange' | 'red' | 'blue' }> = {
  in_stock: { label: 'In Stock', tone: 'green' },
  low_stock: { label: 'Low Stock', tone: 'orange' },
  out_of_stock: { label: 'Out of Stock', tone: 'red' },
  made_to_order: { label: 'Made to Order', tone: 'blue' },
};

export function ProductCatalogPage() {
  const { user } = useAuth();
  const { pushToast } = useToast();
  const queryClient = useQueryClient();

  const canManage = user && ['owner', 'admin', 'manager'].includes(user.role);

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  const [sku, setSku] = useState('');
  const [name, setName] = useState('');
  const [category, setCategory] = useState('Copper Wires');
  const [specifications, setSpecifications] = useState('');
  const [unit, setUnit] = useState('kg');
  const [currency, setCurrency] = useState('USD');
  const [unitPrice, setUnitPrice] = useState('');
  const [moq, setMoq] = useState('');
  const [availabilityStatus, setAvailabilityStatus] = useState<'in_stock' | 'low_stock' | 'out_of_stock' | 'made_to_order'>('in_stock');
  const [stockQuantity, setStockQuantity] = useState('');
  const [leadTime, setLeadTime] = useState('');

  const { data: items = [], isLoading } = useQuery({
    queryKey: ['catalog'],
    queryFn: () => apiRequest<ProductCatalogItem[]>('/settings/catalog'),
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['categories', 'product'],
    queryFn: () => apiRequest<CategoryItem[]>('/categories?category_type=product'),
  });

  const resetForm = () => {
    setEditingId(null);
    setSku('');
    setName('');
    setCategory(categories[0]?.name || 'Copper Wires');
    setSpecifications('');
    setUnit('kg');
    setCurrency('USD');
    setUnitPrice('');
    setMoq('');
    setAvailabilityStatus('in_stock');
    setStockQuantity('');
    setLeadTime('');
    setShowForm(false);
  };

  const startEdit = (item: ProductCatalogItem) => {
    setEditingId(item.id);
    setSku(item.sku);
    setName(item.name);
    setCategory(item.category);
    setSpecifications(item.specifications || '');
    setUnit(item.unit);
    setCurrency(item.currency);
    setUnitPrice(item.verified_unit_price != null ? String(item.verified_unit_price) : '');
    setMoq(item.moq != null ? String(item.moq) : '');
    setAvailabilityStatus(item.availability_status || (item.in_stock ? 'in_stock' : 'out_of_stock'));
    setStockQuantity(item.stock_quantity != null ? String(item.stock_quantity) : '');
    setLeadTime(item.lead_time || '');
    setShowForm(true);
  };

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = {
        sku: sku.trim(),
        name: name.trim(),
        category,
        specifications: specifications.trim() || null,
        unit: unit.trim() || 'unit',
        currency,
        verified_unit_price: unitPrice ? Number(unitPrice) : null,
        moq: moq ? Number(moq) : null,
        availability_status: availabilityStatus,
        in_stock: availabilityStatus === 'in_stock' || availabilityStatus === 'low_stock',
        stock_quantity: stockQuantity !== '' ? Number(stockQuantity) : null,
        lead_time: leadTime.trim() || null,
      };
      if (editingId) {
        return apiRequest(`/settings/catalog/${editingId}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
      }
      return apiRequest('/settings/catalog', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
    },
    onSuccess: () => {
      pushToast('success', editingId ? 'Product updated' : 'Product added to catalog');
      resetForm();
      void queryClient.invalidateQueries({ queryKey: ['catalog'] });
    },
    onError: (err) => pushToast('error', 'Failed to save product', err instanceof Error ? err.message : undefined),
  });

  const quickAvailabilityMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: 'in_stock' | 'out_of_stock' }) =>
      apiRequest(`/settings/catalog/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ availability_status: status }),
      }),
    onSuccess: () => {
      pushToast('success', 'Stock availability updated');
      void queryClient.invalidateQueries({ queryKey: ['catalog'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => apiRequest(`/settings/catalog/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      pushToast('success', 'Product deleted');
      void queryClient.invalidateQueries({ queryKey: ['catalog'] });
    },
  });

  const filtered = items.filter((i) => {
    if (categoryFilter && i.category !== categoryFilter) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return (
        i.sku.toLowerCase().includes(q) ||
        i.name.toLowerCase().includes(q) ||
        (i.specifications || '').toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Product Catalog & Availability</h1>
          <p className="text-sm text-slate-500">
            Manage verified SKUs, unit prices, and live stock availability. Recommended email replies automatically reference this catalog.
          </p>
        </div>
        {canManage && (
          <Button
            onClick={() => {
              if (showForm) resetForm();
              else setShowForm(true);
            }}
          >
            <Plus className="h-4 w-4" /> {showForm ? 'Cancel' : 'Add Product'}
          </Button>
        )}
      </div>

      {showForm && canManage && (
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold">{editingId ? 'Edit Product & Availability' : 'Add Catalog Product'}</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="text-xs font-medium">SKU *</label>
              <Input
                className="mt-1"
                placeholder="CU-WIRE-2.5MM"
                value={sku}
                disabled={Boolean(editingId)}
                onChange={(e) => setSku(e.target.value)}
              />
            </div>
            <div>
              <label className="text-xs font-medium">Product Name *</label>
              <Input
                className="mt-1"
                placeholder="Electrolytic Bare Copper Wire 2.5mm"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <div>
              <label className="text-xs font-medium">Product Category *</label>
              <Select className="mt-1" value={category} onChange={(e) => setCategory(e.target.value)}>
                {categories.map((c) => (
                  <option key={c.id} value={c.name}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div>
              <label className="text-xs font-medium">Availability *</label>
              <Select
                className="mt-1"
                value={availabilityStatus}
                onChange={(e) =>
                  setAvailabilityStatus(e.target.value as 'in_stock' | 'low_stock' | 'out_of_stock' | 'made_to_order')
                }
              >
                <option value="in_stock">In Stock</option>
                <option value="low_stock">Low Stock</option>
                <option value="out_of_stock">Out of Stock</option>
                <option value="made_to_order">Made to Order</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">Stock Qty</label>
              <Input
                className="mt-1"
                type="number"
                placeholder="500"
                value={stockQuantity}
                onChange={(e) => setStockQuantity(e.target.value)}
              />
            </div>
            <div>
              <label className="text-xs font-medium">Currency</label>
              <Select className="mt-1" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
                <option value="INR">INR</option>
                <option value="GBP">GBP</option>
                <option value="AED">AED</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">Verified Unit Price</label>
              <Input
                className="mt-1"
                type="number"
                step="0.01"
                placeholder="10.85"
                value={unitPrice}
                onChange={(e) => setUnitPrice(e.target.value)}
              />
            </div>
            <div>
              <label className="text-xs font-medium">Unit</label>
              <Input className="mt-1" placeholder="kg / unit / meter" value={unit} onChange={(e) => setUnit(e.target.value)} />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="text-xs font-medium">MOQ</label>
              <Input className="mt-1" type="number" placeholder="100" value={moq} onChange={(e) => setMoq(e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <label className="text-xs font-medium">Dispatch / Lead Time</label>
              <Input
                className="mt-1"
                placeholder="e.g. Ships within 48 hours / 10-14 business days"
                value={leadTime}
                onChange={(e) => setLeadTime(e.target.value)}
              />
            </div>
          </div>

          <div>
            <label className="text-xs font-medium">Technical Specifications</label>
            <Textarea
              className="mt-1"
              rows={2}
              placeholder="99.97% pure Cu, Annealed, IEC 60228"
              value={specifications}
              onChange={(e) => setSpecifications(e.target.value)}
            />
          </div>

          <div className="flex gap-2">
            <Button disabled={!sku.trim() || !name.trim() || saveMutation.isPending} onClick={() => saveMutation.mutate()}>
              {saveMutation.isPending ? 'Saving...' : editingId ? 'Update Product' : 'Save Product'}
            </Button>
            <Button variant="outline" onClick={resetForm}>
              Cancel
            </Button>
          </div>
        </Card>
      )}

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-md">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <Input
            className="pl-9"
            placeholder="Search SKU, product name, or specs..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Select className="w-56" value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.name}>
              {c.name}
            </option>
          ))}
        </Select>
      </div>

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No products in your catalog yet"
          description="Add your products, verified prices, and stock availability so MailDesk recommends accurate replies to customer enquiries."
        />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/70 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                <th className="px-4 py-3 font-medium">Product & SKU</th>
                <th className="px-4 py-3 font-medium">Category</th>
                <th className="px-4 py-3 font-medium">Availability</th>
                <th className="px-4 py-3 font-medium">Stock Qty</th>
                <th className="px-4 py-3 font-medium">Verified Price</th>
                <th className="px-4 py-3 font-medium">MOQ & Lead Time</th>
                {canManage && <th className="px-4 py-3 font-medium">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {filtered.map((item) => {
                const badge = AVAILABILITY_BADGE[item.availability_status] ||
                  (item.in_stock ? AVAILABILITY_BADGE.in_stock : AVAILABILITY_BADGE.out_of_stock);
                return (
                  <tr key={item.id}>
                    <td className="px-4 py-3">
                      <div className="flex items-start gap-2">
                        <Package className="h-4 w-4 text-teal-600 mt-0.5 shrink-0" />
                        <div>
                          <p className="font-semibold text-slate-900 dark:text-white">{item.name}</p>
                          <p className="text-xs text-slate-500">
                            SKU: {item.sku} {item.specifications ? `• ${item.specifications}` : ''}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone="teal">{item.category}</Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={badge.tone}>{badge.label}</Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-300">
                      {item.stock_quantity != null ? `${item.stock_quantity} ${item.unit}` : '—'}
                    </td>
                    <td className="px-4 py-3 font-medium">
                      {item.verified_unit_price != null
                        ? `${item.currency} ${Number(item.verified_unit_price).toFixed(2)} / ${item.unit}`
                        : 'Quote on request'}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {item.moq ? `MOQ ${item.moq} ${item.unit}` : 'No MOQ'}
                      {item.lead_time ? ` • ${item.lead_time}` : ''}
                    </td>
                    {canManage && (
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1.5">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              quickAvailabilityMutation.mutate({
                                id: item.id,
                                status: item.in_stock ? 'out_of_stock' : 'in_stock',
                              })
                            }
                          >
                            {item.in_stock ? 'Mark Out' : 'Mark In'}
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => startEdit(item)}>
                            <Edit2 className="h-3.5 w-3.5" />
                          </Button>
                          <Button size="sm" variant="danger" onClick={() => deleteMutation.mutate(item.id)}>
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
