import React, { createContext, useContext, useState } from 'react';

export type Lang = 'th' | 'en';

const dictionary = {
  th: {
    appName: 'STD AI GUARDIAN',
    appSub: 'V2.0 Enterprise',
    demoBanner:
      'โหมดพรีวิว UI (Phase 3 Shell) — ข้อมูล IT/Security/AI ที่ยังไม่เชื่อมฐานข้อมูลจริงเป็นข้อมูลตัวอย่างสำหรับตรวจรับหน้าจอเท่านั้น ส่วน Login / Approvals / Audit Log พร้อมเชื่อม Backend Phase 2',
    navMain: 'ภาพรวมและ AI',
    navItOps: 'งานปฏิบัติการ IT',
    navSecurity: 'ความปลอดภัยไซเบอร์',
    navGovernance: 'ธรรมาภิบาลและรายงาน',
    navAdmin: 'ผู้ดูแลระบบ',
    dashboard: 'แดชบอร์ดหลัก',
    chatbot: 'AI แชทบอท',
    orchestrator: 'AI Orchestrator',
    itOpsCenter: 'ศูนย์ปฏิบัติการ IT',
    helpdesk: 'IT Helpdesk & Tickets',
    assets: 'จัดการทรัพย์สิน IT',
    qrScanner: 'สแกน QR ทรัพย์สิน',
    securityCenter: 'ศูนย์ความปลอดภัย',
    vulnerabilities: 'ผลสแกนช่องโหว่',
    knowledgeBase: 'คลังความรู้ (KB / RAG)',
    approvals: 'ศูนย์อนุมัติ (HITL)',
    agentHistory: 'ประวัติการทำงาน Agent',
    reports: 'รายงานและวิเคราะห์',
    users: 'จัดการผู้ใช้งาน',
    roles: 'บทบาทและสิทธิ์ (RBAC)',
    auditLog: 'Audit Log',
    settings: 'ตั้งค่าระบบ',
    logout: 'ออกจากระบบ',
    pendingApprovals: 'รออนุมัติ',
    search: 'ค้นหา...',
    lightMode: 'โหมดสว่าง',
    darkMode: 'โหมดมืด',
  },
  en: {
    appName: 'STD AI GUARDIAN',
    appSub: 'V2.0 Enterprise',
    demoBanner:
      'UI PREVIEW MODE (Phase 3 Shell) — Unconnected IT/Security/AI datasets shown here are sample preview data for layout review only. Login / Approvals / Audit Log wire directly to the Phase 2 Backend API.',
    navMain: 'Overview & AI',
    navItOps: 'IT Operations',
    navSecurity: 'Cybersecurity',
    navGovernance: 'Governance & Reports',
    navAdmin: 'Administration',
    dashboard: 'Main Dashboard',
    chatbot: 'AI Chatbot',
    orchestrator: 'AI Orchestrator',
    itOpsCenter: 'IT Operations Center',
    helpdesk: 'IT Helpdesk & Tickets',
    assets: 'IT Asset Management',
    qrScanner: 'QR Scanner',
    securityCenter: 'Security Center',
    vulnerabilities: 'Vulnerability Results',
    knowledgeBase: 'Knowledge Base (RAG)',
    approvals: 'Human Approval Center',
    agentHistory: 'Agent Execution History',
    reports: 'Reports & Analytics',
    users: 'User Management',
    roles: 'Roles & Permissions',
    auditLog: 'Audit Log',
    settings: 'System Settings',
    logout: 'Sign Out',
    pendingApprovals: 'Pending',
    search: 'Search...',
    lightMode: 'Light Mode',
    darkMode: 'Dark Mode',
  },
} as const;

type Dictionary = { [K in keyof (typeof dictionary)['th']]: string };

interface I18nValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: Dictionary;
}

const I18nContext = createContext<I18nValue>({
  lang: 'th',
  setLang: () => undefined,
  t: dictionary.th,
});

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLang] = useState<Lang>('th');
  return (
    <I18nContext.Provider value={{ lang, setLang, t: dictionary[lang] }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  return useContext(I18nContext);
}
