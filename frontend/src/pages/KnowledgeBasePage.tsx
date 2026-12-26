import React, { useEffect, useState } from 'react';
import { RefreshCw, Search, Upload } from 'lucide-react';
import { DataTable, type Column } from '../components/DataTable';
import { Modal } from '../components/Modal';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { useAuth } from '../stores/AuthContext';
import type { KBDocumentItem, KBSearchResultItem } from '../types';

export const KnowledgeBasePage: React.FC = () => {
  const { user } = useAuth();
  const canWrite =
    user?.role_code === 'project_owner' ||
    user?.role_code === 'it_admin' ||
    user?.role_code === 'security_admin' ||
    user?.permissions.includes('kb:write');

  const [docs, setDocs] = useState<KBDocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<KBSearchResultItem[] | null>(null);

  const [form, setForm] = useState({
    title: '',
    category: 'IT Operations',
    file_name: 'manual.md',
    content: '',
    min_role_code: 'employee',
    department_scope: 'All',
  });

  const loadDocs = async () => {
    setLoading(true);
    try {
      setDocs(await api.listKbDocuments());
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'โหลดคลังความรู้ไม่สำเร็จ' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDocs();
  }, []);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setForm((prev) => ({
      ...prev,
      file_name: file.name,
      title: prev.title || file.name.replace(/\.[^.]+$/, ''),
      content: text,
    }));
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const created = await api.createKbDocument(form);
      setUploadOpen(false);
      setForm({ title: '', category: 'IT Operations', file_name: 'manual.md', content: '', min_role_code: 'employee', department_scope: 'All' });
      setNotice({ type: 'ok', text: `เพิ่มคู่มือ "${created.title}" (${created.chunk_count} chunks) ลงคลังความรู้ภายในแล้ว` });
      await loadDocs();
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'อัปโหลดเอกสารไม่สำเร็จ' });
    } finally {
      setSaving(false);
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    try {
      setSearchResults(await api.searchKb(searchQuery.trim(), 5));
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : 'ค้นหาไม่สำเร็จ' });
    }
  };

  const columns: Column<KBDocumentItem>[] = [
    { key: 'doc_uuid', header: 'Doc ID', render: (r) => <span className="font-mono text-xs font-semibold">{r.doc_uuid.slice(0, 8)}</span> },
    { key: 'title', header: 'Document Title' },
    { key: 'category', header: 'Category' },
    { key: 'min_role_code', header: 'ACL Min Role', render: (r) => <span className="font-mono text-xs text-cyanBrand-dark dark:text-cyanBrand">{r.min_role_code}</span> },
    { key: 'department_scope', header: 'Dept Scope' },
    { key: 'chunk_count', header: 'Chunks' },
    { key: 'index_status', header: 'Index Status', render: (r) => <StatusBadge value={r.index_status} /> },
    { key: 'created_at', header: 'Created', render: (r) => <span className="font-mono text-xs">{new Date(r.created_at).toLocaleDateString('th-TH')}</span> },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Knowledge Base (Internal RAG)"
        subtitle="คลังคู่มือจริงขององค์กรใน PostgreSQL พร้อมการกรองสิทธิ์ ACL (ใช้งานร่วมกับ AI Chatbot)"
        badge={<StatusBadge value="active" label="Live Database" />}
        actions={
          <>
            <button type="button" onClick={() => void loadDocs()} className="ent-btn-secondary">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              รีเฟรช
            </button>
            {canWrite && (
              <button type="button" onClick={() => setUploadOpen(true)} className="ent-btn-emerald">
                <Upload className="h-4 w-4" />
                เพิ่มคู่มือ / เอกสาร
              </button>
            )}
          </>
        }
      />

      {notice && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs font-medium ${
            notice.type === 'ok'
              ? 'border-emeraldBrand/40 bg-emeraldBrand/10 text-emeraldBrand'
              : 'border-dangerBrand/40 bg-dangerBrand/10 text-dangerBrand'
          }`}
        >
          {notice.text}
        </div>
      )}

      {/* ACL-Filtered Search */}
      <div className="ent-card p-4">
        <form onSubmit={handleSearch} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="ทดสอบค้นหาคู่มือภายในตามสิทธิ์ ACL (เช่น 'VPN', 'QR', 'incident')..."
              className="ent-input pl-9"
            />
          </div>
          <button type="submit" className="ent-btn-primary">ค้นหา</button>
        </form>
        {searchResults && (
          <div className="mt-3 space-y-2">
            {searchResults.length === 0 ? (
              <p className="text-xs text-slate-500">ไม่พบข้อความที่ตรงกันในคลังคู่มือที่สิทธิ์ของคุณเข้าถึงได้</p>
            ) : (
              searchResults.map((hit, i) => (
                <div key={`${hit.doc_uuid}-${hit.chunk_index}-${i}`} className="rounded-lg border border-cyanBrand/30 bg-cyanBrand/5 p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-navy dark:text-white">{hit.title}</span>
                    <span className="font-mono text-[10px] text-cyanBrand-dark dark:text-cyanBrand">{hit.min_role_code}+</span>
                  </div>
                  <p className="mt-1 text-slate-600 dark:text-slate-300">{hit.snippet}</p>
                </div>
              ))
            )}
          </div>
        )}
      </div>

      <DataTable
        columns={columns}
        data={docs}
        searchPlaceholder="ค้นหาชื่อเอกสาร, หมวดหมู่, ACL..."
        emptyText={loading ? 'กำลังโหลดข้อมูลจาก PostgreSQL...' : 'ยังไม่มีเอกสารในคลังความรู้'}
      />

      <Modal open={uploadOpen} title="เพิ่มคู่มือ / เอกสารลงคลังความรู้ภายใน" subtitle="รองรับวางข้อความโดยตรง หรือเลือกไฟล์ .md / .txt" onClose={() => setUploadOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold">เลือกไฟล์ข้อความ (.md / .txt) — ไม่บังคับ</label>
            <input type="file" accept=".md,.txt,.csv,.json" onChange={(e) => void handleFileChange(e)} className="ent-input" />
          </div>
          <div>
            <label className="mb-1 block font-semibold">ชื่อเอกสาร *</label>
            <input required className="ent-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block font-semibold">หมวดหมู่ *</label>
              <input required className="ent-input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">ACL Min Role</label>
              <select className="ent-input" value={form.min_role_code} onChange={(e) => setForm({ ...form, min_role_code: e.target.value })}>
                <option value="employee">employee</option>
                <option value="it_technician">it_technician</option>
                <option value="auditor">auditor</option>
                <option value="it_admin">it_admin</option>
                <option value="security_admin">security_admin</option>
                <option value="project_owner">project_owner</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block font-semibold">Dept Scope</label>
              <input required className="ent-input" value={form.department_scope} onChange={(e) => setForm({ ...form, department_scope: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="mb-1 block font-semibold">เนื้อหาคู่มือ *</label>
            <textarea required minLength={10} rows={6} className="ent-input" value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setUploadOpen(false)} className="ent-btn-secondary">ยกเลิก</button>
            <button type="submit" disabled={saving} className="ent-btn-emerald">{saving ? 'กำลังบันทึก...' : 'บันทึกเข้าคลังความรู้'}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
