"use client";

import React, { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function AdminUsersPage() {
  const { user } = useAuth();
  const [error, setError] = useState("");
  const [users, setUsers] = useState<any[]>([]);

  const load = () => {
    apiFetch("/api/admin/users").then((d) => setUsers(d.users || [])).catch((err) => setError(err.message));
  };

  useEffect(() => {
    if (user?.role === "super_admin") {
      load();
    }
  }, [user]);

  const updateRole = async (id: string, role: string, is_active: boolean) => {
    setError("");
    try {
      await apiFetch(`/api/admin/users/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ role, is_active }),
      });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    }
  };

  if (user?.role !== "super_admin") {
    return <div className="py-12 text-center text-sm text-slate-500">Super Administrator access required.</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">User Management</h1>
        <p className="text-sm text-slate-500">Manage student, campus administrator, and super administrator roles.</p>
      </div>

      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      <Card className="p-6">
        <div role="region" aria-label="Campus user accounts" tabIndex={0} className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs text-slate-500">
                <th className="py-2 pr-4 font-medium">Name</th>
                <th className="py-2 pr-4 font-medium">Email</th>
                <th className="py-2 pr-4 font-medium">Department</th>
                <th className="py-2 pr-4 font-medium">Role</th>
                <th className="py-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="py-3 pr-4 font-medium text-slate-900">{u.full_name || "—"}</td>
                  <td className="py-3 pr-4 text-slate-600">{u.email}</td>
                  <td className="py-3 pr-4 text-slate-500">{u.department || "—"}</td>
                  <td className="py-3 pr-4">
                    <select
                      aria-label={`Role for ${u.email}`}
                      disabled={u.id === user.id}
                      value={u.role}
                      onChange={(e) => updateRole(u.id, e.target.value, Boolean(u.is_active))}
                      className="px-2.5 py-1 border border-slate-300 rounded-md text-xs bg-white"
                    >
                      <option value="student">student</option>
                      <option value="campus_admin">campus_admin</option>
                      <option value="super_admin">super_admin</option>
                    </select>
                  </td>
                  <td className="py-3">
                    <button
                      disabled={u.id === user.id}
                      aria-label={`${u.is_active ? "Deactivate" : "Activate"} ${u.email}`}
                      onClick={() => updateRole(u.id, u.role, !u.is_active)}
                      className={`px-2.5 py-1 rounded-full text-xs font-medium ${
                        u.is_active ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
                      }`}
                    >
                      {u.is_active ? "Active" : "Disabled"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
