import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Lock, Mail, ShieldCheck } from 'lucide-react';
import { BrandMark } from '../components/BrandMark';
import { useAuth } from '../stores/AuthContext';

export const LoginPage: React.FC = () => {
  const { login, loginMfa } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mfaChallengeToken, setMfaChallengeToken] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mfaChallengeToken) {
        await loginMfa(mfaChallengeToken, mfaCode.trim());
        navigate('/dashboard');
        return;
      }
      const outcome = await login(email, password);
      if (outcome.mfaRequired && outcome.mfaChallengeToken) {
        setMfaChallengeToken(outcome.mfaChallengeToken);
        setMfaCode('');
        return;
      }
      navigate('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ไม่สามารถเข้าสู่ระบบได้');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen overflow-hidden bg-navy-dark text-slate-100">
      {/* Studio Architectural Backdrop */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            'radial-gradient(900px 600px at 18% 20%, rgba(33, 198, 215, 0.14), transparent 60%), radial-gradient(760px 540px at 85% 82%, rgba(21, 157, 121, 0.14), transparent 60%), linear-gradient(160deg, #08101E 0%, #0E1D34 55%, #091525 100%)',
        }}
      />
      <div className="guardian-grid-bg pointer-events-none absolute inset-0" />

      {/* Left Signature Showcase Panel */}
      <div className="relative hidden w-[52%] flex-col justify-between p-14 lg:flex">
        {/* Precision concentric radar rings */}
        <div className="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">
          <div className="h-[520px] w-[520px] rounded-full border border-white/[0.045]" />
          <div className="absolute inset-16 rounded-full border border-cyanBrand/[0.08]" />
          <div className="absolute inset-32 rounded-full border border-emeraldBrand/[0.09]" />
        </div>

        <div className="relative flex flex-col items-center text-center">
          <BrandMark size="2xl" />
          <h1 className="mt-4 text-[22px] font-semibold tracking-[-0.02em] text-white">
            STD AI GUARDIAN
          </h1>
          <p className="mt-1 font-mono text-[10.5px] tracking-[0.14em] text-cyanBrand/90">
            V2.0 · HUMAN-CONTROLLED PLATFORM
          </p>
        </div>

        <div className="relative max-w-md space-y-6">
          <span className="inline-flex items-center gap-2 rounded-full border border-emeraldBrand/30 bg-emeraldBrand/10 px-3 py-1 font-mono text-[10.5px] font-medium text-emeraldBrand-light">
            <span className="guardian-pulse h-1.5 w-1.5 rounded-full bg-emeraldBrand-light" />
            SECURITY INTERLOCK ENGAGED
          </span>
          <h2 className="text-[36px] font-semibold leading-[1.18] tracking-[-0.03em] text-white">
            ศูนย์กลาง IT &amp; Cybersecurity
            <br />
            <span className="bg-gradient-to-r from-cyanBrand to-emeraldBrand-light bg-clip-text text-transparent">
              ที่เรียบหรู แม่นยำ ควบคุมได้
            </span>
          </h2>
          <p className="text-[14px] leading-relaxed text-slate-300/85">
            AI ทำหน้าที่วิเคราะห์ เสนอแนวทาง และดำเนินงานเฉพาะที่ได้รับอนุญาตเท่านั้น
            โดยมี Project Owner เป็นผู้มีอำนาจอนุมัติขั้นสุดท้ายทุกขั้นตอน
          </p>

          <div className="grid grid-cols-2 gap-3 pt-2">
            <div className="rounded-2xl border border-white/[0.08] bg-white/[0.035] p-4 backdrop-blur-md">
              <p className="text-[12px] font-semibold text-white">Security by Design</p>
              <p className="mt-1 font-mono text-[10.5px] text-slate-400">
                Argon2id · HttpOnly · CSRF · Hash Chain
              </p>
            </div>
            <div className="rounded-2xl border border-white/[0.08] bg-white/[0.035] p-4 backdrop-blur-md">
              <p className="text-[12px] font-semibold text-white">Human-in-the-Loop</p>
              <p className="mt-1 font-mono text-[10.5px] text-slate-400">
                SHA-256 Binding · Single-Use Nonce
              </p>
            </div>
          </div>
        </div>

        <p className="relative font-mono text-[11px] text-slate-500">
          © 2026 STD PRODUCTION IT DEPARTMENT · INTERNAL ENTERPRISE EDITION
        </p>
      </div>

      {/* Right Frosted Vault Auth Card */}
      <div className="relative flex flex-1 items-center justify-center p-6 lg:p-12">
        <div
          className="guardian-enter w-full max-w-[420px] rounded-[26px] border border-white/[0.12] bg-white/[0.94] p-8 text-navy backdrop-blur-2xl sm:p-9"
          style={{
            boxShadow:
              '0 30px 70px -20px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.9)',
          }}
        >
          <div className="mb-6 flex flex-col items-center text-center lg:hidden">
            <BrandMark size="xl" />
            <p className="mt-3 text-[16px] font-semibold text-navy">STD AI GUARDIAN V2.0</p>
            <p className="font-mono text-[10px] tracking-wider text-cyanBrand-dark">
              ENTERPRISE SECURITY
            </p>
          </div>

          <div className="mb-7">
            <h2 className="text-[26px] font-semibold tracking-[-0.03em] text-navy">เข้าสู่ระบบ</h2>
            <p className="mt-1 text-[13px] text-slate-500">
              ยืนยันตัวตนด้วยบัญชีองค์กร STD PRODUCTION
            </p>
          </div>

          {error && (
            <div className="mb-5 rounded-xl border border-dangerBrand/30 bg-dangerBrand/[0.08] px-3.5 py-2.5 text-[12.5px] font-medium text-dangerBrand">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mfaChallengeToken ? (
              <div>
                <label htmlFor="mfaCode" className="mb-1.5 block text-[11.5px] font-semibold text-navy/80">
                  รหัสยืนยันตัวตน MFA (6 หลัก)
                </label>
                <input
                  id="mfaCode"
                  type="text"
                  inputMode="numeric"
                  pattern="\d{6,8}"
                  required
                  autoFocus
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value.replace(/\D/g, '').slice(0, 8))}
                  placeholder="000000"
                  className="ent-input py-2.5 text-center font-mono text-lg tracking-[0.35em]"
                  autoComplete="one-time-code"
                />
                <button
                  type="button"
                  onClick={() => {
                    setMfaChallengeToken(null);
                    setMfaCode('');
                    setError('');
                  }}
                  className="mt-2 text-xs font-medium text-cyanBrand-dark hover:underline"
                >
                  ← กลับไปแก้ไขอีเมล / รหัสผ่าน
                </button>
              </div>
            ) : (
              <>
                <div>
                  <label htmlFor="email" className="mb-1.5 block text-[11.5px] font-semibold text-navy/80">
                    อีเมลองค์กร
                  </label>
                  <div className="relative">
                    <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="email"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@stdproduction.co.th"
                      className="ent-input py-2.5 pl-10"
                      autoComplete="email"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="password" className="mb-1.5 block text-[11.5px] font-semibold text-navy/80">
                    รหัสผ่าน
                  </label>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="password"
                      type={showPw ? 'text' : 'password'}
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="ent-input py-2.5 pl-10 pr-10"
                      autoComplete="current-password"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPw((v) => !v)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 transition hover:text-navy"
                      aria-label="Toggle password visibility"
                    >
                      {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
              </>
            )}

            <button type="submit" disabled={loading} className="ent-btn-primary mt-2 w-full py-2.5 text-[14px]">
              {loading
                ? 'กำลังตรวจสอบสิทธิ์...'
                : mfaChallengeToken
                  ? 'ยืนยันรหัส MFA'
                  : 'เข้าสู่ระบบ'}
            </button>
          </form>

          <div className="mt-6 flex items-center justify-center gap-1.5 border-t border-navy/[0.06] pt-4 text-[10.5px] text-slate-500 sm:text-[11px]">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-emeraldBrand" />
            <span className="whitespace-nowrap">PostgreSQL · HttpOnly Cookie · CSRF Protected</span>
          </div>
        </div>
      </div>
    </div>
  );
};
