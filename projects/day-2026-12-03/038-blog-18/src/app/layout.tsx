import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "달 탐사 기록 블로그",
  description: "달 탐사 역사와 달 관측 기록을 블로그에 쓰고, 탐사 이름으로 글을 검색할 수 있다. 회원가입과 로그인으로 나만의 관측 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
