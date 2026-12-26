import React, { useEffect, useRef, useState } from 'react';
import { Camera, CameraOff, QrCode, Search } from 'lucide-react';
import { PageHeader } from '../components/PageHeader';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import type { AssetItem } from '../types';

export const QrScannerPage: React.FC = () => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [manualCode, setManualCode] = useState('');
  const [foundAsset, setFoundAsset] = useState<AssetItem | null>(null);
  const [lookupError, setLookupError] = useState('');
  const [loading, setLoading] = useState(false);

  const stopCamera = () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setCameraActive(false);
  };

  useEffect(() => stopCamera, []);

  const startCamera = async () => {
    setCameraError('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraActive(true);
    } catch {
      setCameraError('ไม่สามารถเปิดกล้องได้ กรุณาอนุญาตสิทธิ์กล้องในเบราว์เซอร์ หรือใช้การกรอกรหัส QR ด้านขวา');
    }
  };

  const handleLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    const code = manualCode.trim();
    if (!code) return;
    setLookupError('');
    setFoundAsset(null);
    setLoading(true);
    try {
      const asset = await api.qrLookup(code);
      setFoundAsset(asset);
    } catch (err) {
      setLookupError(err instanceof Error ? err.message : 'ไม่พบทรัพย์สินที่ตรงกับรหัส QR นี้');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="QR Scanner"
        subtitle="ตรวจสอบข้อมูลทรัพย์สิน IT จริงจาก PostgreSQL ด้วยกล้อง Browser Camera API หรือรหัส QR"
        badge={<StatusBadge value="active" label="Live Database" />}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="ent-card p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-sm font-bold text-navy dark:text-white">
              <Camera className="h-4 w-4 text-cyanBrand" />
              Browser Camera Scanner
            </h3>
            {cameraActive ? (
              <button type="button" onClick={stopCamera} className="ent-btn-danger py-1.5 text-xs">
                <CameraOff className="h-3.5 w-3.5" />
                ปิดกล้อง
              </button>
            ) : (
              <button type="button" onClick={startCamera} className="ent-btn-emerald py-1.5 text-xs">
                <Camera className="h-3.5 w-3.5" />
                เปิดกล้องสแกน
              </button>
            )}
          </div>

          <div className="relative flex aspect-video items-center justify-center overflow-hidden rounded-xl border-2 border-dashed border-slate-300 bg-navy-dark dark:border-slate-700">
            <video ref={videoRef} className={`h-full w-full object-cover ${cameraActive ? '' : 'hidden'}`} muted playsInline />
            {!cameraActive && (
              <div className="text-center text-slate-400">
                <QrCode className="mx-auto h-12 w-12 opacity-60" />
                <p className="mt-2 text-xs">กด “เปิดกล้องสแกน” เพื่อเปิดกล้องอ่านรหัส QR ทรัพย์สิน</p>
              </div>
            )}
          </div>
          {cameraError && (
            <p className="mt-3 rounded-lg bg-warningBrand/15 px-3 py-2 text-xs text-amber-800 dark:text-warningBrand">
              {cameraError}
            </p>
          )}
        </div>

        <div className="ent-card p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-navy dark:text-white">
            <Search className="h-4 w-4 text-emeraldBrand" />
            ค้นหาทรัพย์สินจากฐานข้อมูลด้วยรหัส QR / Asset ID
          </h3>
          <form onSubmit={handleLookup} className="flex gap-2">
            <input
              type="text"
              value={manualCode}
              onChange={(e) => setManualCode(e.target.value)}
              placeholder="กรอก QR Code หรือ Asset ID เช่น QR-DEMO-001"
              className="ent-input flex-1 font-mono"
            />
            <button type="submit" disabled={loading} className="ent-btn-primary">
              {loading ? 'กำลังค้น...' : 'ตรวจสอบ'}
            </button>
          </form>

          {lookupError && (
            <div className="mt-4 rounded-lg border border-dangerBrand/30 bg-dangerBrand/10 px-3 py-2 text-xs text-dangerBrand">
              {lookupError}
            </div>
          )}

          {foundAsset && (
            <div className="mt-4 rounded-xl border border-emeraldBrand/40 bg-emeraldBrand/5 p-4 text-sm">
              <div className="flex items-center justify-between">
                <p className="font-bold text-navy dark:text-white">{foundAsset.asset_name}</p>
                <StatusBadge value={foundAsset.asset_status} />
              </div>
              <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
                <div><dt className="text-slate-500">Asset ID</dt><dd className="font-mono font-semibold">{foundAsset.asset_id}</dd></div>
                <div><dt className="text-slate-500">QR Code</dt><dd className="font-mono font-semibold">{foundAsset.qr_code}</dd></div>
                <div><dt className="text-slate-500">Brand / Model</dt><dd>{foundAsset.brand} {foundAsset.model}</dd></div>
                <div><dt className="text-slate-500">Serial</dt><dd className="font-mono">{foundAsset.serial_number}</dd></div>
                <div><dt className="text-slate-500">IP Address</dt><dd className="font-mono">{foundAsset.ip_address || '-'}</dd></div>
                <div><dt className="text-slate-500">Department</dt><dd>{foundAsset.department}</dd></div>
              </dl>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
