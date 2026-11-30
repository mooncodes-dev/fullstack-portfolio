import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "야간 근무 날씨 기록 페이지",
  description: "야간 근무일의 날씨와 출퇴근 대비를 기록하고, 회원가입과 로그인으로 나만의 기록을 관리할 수 있다. 지역 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
