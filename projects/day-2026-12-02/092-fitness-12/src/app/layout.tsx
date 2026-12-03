import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사이클링 기록 페이지",
  description: "사이클링 코스와 라이딩 기록을 공유하고, 코스 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 라이딩 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
