import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "억새 명소 날씨 기록 페이지",
  description: "억새 명소와 절정 시기를 기록하고, 명소 이름으로 검색할 수 있다. 관리자가 명소 기록을 검수하고 지역을 관리할 수 있다. 회원가입과 로그인으로 지역을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
