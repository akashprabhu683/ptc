import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { UserPlus } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { EmployeeItem } from '@/types';
import { Badge, Button, Card, Input, Select, Skeleton } from '@/components/ui';

export function EmployeesPage() {
  const { user } = useAuth();
  const { pushToast } = useToast();
  const queryClient = useQueryClient();

  const [showAdd, setShowAdd] = useState(false);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<'employee' | 'manager' | 'admin'>('employee');
  const [department, setDepartment] = useState('');
  const [password, setPassword] = useState('');

  const { data: employees = [], isLoading } = useQuery({
    queryKey: ['employees'],
    queryFn: () => apiRequest<EmployeeItem[]>('/employees'),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest('/employees', {
        method: 'POST',
        body: JSON.stringify({
          full_name: fullName,
          email,
          role,
          department: department || null,
          password,
        }),
      }),
    onSuccess: () => {
      pushToast('success', 'Employee account created');
      setShowAdd(false);
      setFullName('');
      setEmail('');
      setDepartment('');
      setPassword('');
      void queryClient.invalidateQueries({ queryKey: ['employees'] });
    },
    onError: (err) => pushToast('error', 'Failed to add employee', err instanceof Error ? err.message : undefined),
  });

  const toggleActiveMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) =>
      apiRequest(`/employees/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: isActive }),
      }),
    onSuccess: () => {
      pushToast('success', 'Employee status updated');
      void queryClient.invalidateQueries({ queryKey: ['employees'] });
    },
  });

  const isAdmin = user?.role === 'owner' || user?.role === 'admin';

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Team & Workload</h1>
          <p className="text-sm text-slate-500">
            Monitor assigned enquiries, pending queues, resolution rates, and response SLAs.
          </p>
        </div>
        {isAdmin && (
          <Button onClick={() => setShowAdd((v) => !v)}>
            <UserPlus className="h-4 w-4" /> Add Employee
          </Button>
        )}
      </div>

      {showAdd && isAdmin && (
        <Card className="p-4 grid grid-cols-1 gap-3 sm:grid-cols-6 items-end">
          <div>
            <label className="text-xs text-slate-500">Full Name *</label>
            <Input value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Rohan Verma" />
          </div>
          <div>
            <label className="text-xs text-slate-500">Email *</label>
            <Input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="rohan@company.com" />
          </div>
          <div>
            <label className="text-xs text-slate-500">Role</label>
            <Select value={role} onChange={(e) => setRole(e.target.value as 'employee' | 'manager' | 'admin')}>
              <option value="employee">Employee</option>
              <option value="manager">Manager</option>
              <option value="admin">Admin</option>
            </Select>
          </div>
          <div>
            <label className="text-xs text-slate-500">Department</label>
            <Input value={department} onChange={(e) => setDepartment(e.target.value)} placeholder="Copper Sales" />
          </div>
          <div>
            <label className="text-xs text-slate-500">Initial Password *</label>
            <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Min 8 chars" />
          </div>
          <Button
            disabled={!fullName || !email || password.length < 8 || createMutation.isPending}
            onClick={() => createMutation.mutate()}
          >
            Create
          </Button>
        </Card>
      )}

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/70 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                <th className="px-4 py-3 font-medium">Team Member</th>
                <th className="px-4 py-3 font-medium">Role</th>
                <th className="px-4 py-3 font-medium">Assigned</th>
                <th className="px-4 py-3 font-medium">Pending</th>
                <th className="px-4 py-3 font-medium">Urgent</th>
                <th className="px-4 py-3 font-medium">Resolved</th>
                <th className="px-4 py-3 font-medium">Avg Response</th>
                <th className="px-4 py-3 font-medium">Status</th>
                {isAdmin && <th className="px-4 py-3 font-medium">Action</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {employees.map((emp) => (
                <tr key={emp.id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900 dark:text-white">{emp.full_name}</p>
                    <p className="text-xs text-slate-500">
                      {emp.email} {emp.department ? `• ${emp.department}` : ''}
                    </p>
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone="teal" className="uppercase text-[10px]">
                      {emp.role}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 font-medium">{emp.assigned_count}</td>
                  <td className="px-4 py-3">
                    <Badge tone={emp.pending_count > 0 ? 'orange' : 'neutral'}>{emp.pending_count}</Badge>
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={emp.urgent_count > 0 ? 'red' : 'neutral'}>{emp.urgent_count}</Badge>
                  </td>
                  <td className="px-4 py-3 text-emerald-700 font-medium">{emp.resolved_count}</td>
                  <td className="px-4 py-3 text-slate-500">
                    {emp.avg_response_minutes != null ? `${emp.avg_response_minutes} min` : '—'}
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={emp.is_active ? 'green' : 'red'}>{emp.is_active ? 'Active' : 'Inactive'}</Badge>
                  </td>
                  {isAdmin && (
                    <td className="px-4 py-3">
                      {emp.id !== user?.id && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => toggleActiveMutation.mutate({ id: emp.id, isActive: !emp.is_active })}
                        >
                          {emp.is_active ? 'Deactivate' : 'Activate'}
                        </Button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
