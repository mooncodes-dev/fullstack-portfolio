import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "혼자 여행 일지",
  description: "혼자 떠난 여행 기록과 팁을 공유하고, 도시 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 여행 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
