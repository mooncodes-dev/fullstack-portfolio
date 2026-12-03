import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "시장 투어 일지",
  description: "전통시장 탐방과 먹거리 기록을 공유하고, 시장 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 시장 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
