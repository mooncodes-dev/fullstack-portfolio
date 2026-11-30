import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "크로스핏 와드 기록 사이트",
  description: "크로스핏 와드와 기록 시간을 공유하고, 와드 이름으로 기록을 검색할 수 있다. 회원가입과 로그인으로 나만의 와드 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
