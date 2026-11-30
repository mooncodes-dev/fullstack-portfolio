import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수면 전 스트레칭 페이지",
  description: "잠들기 전 스트레칭 루틴과 수면 팁을 기록하고, 회원가입과 로그인으로 나만의 루틴을 관리할 수 있다. 루틴 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
