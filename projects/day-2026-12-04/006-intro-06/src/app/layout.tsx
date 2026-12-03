import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "백패커의 자기소개 페이지",
  description: "배낭 하나 메고 세계를 여행한 백패커의 여정과 팁을 소개하고, 나라 이름으로 소개글을 검색할 수 있다. 회원가입과 로그인으로 나만의 여행 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
