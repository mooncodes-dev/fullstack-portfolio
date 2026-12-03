import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 수경재배 도전 블로그",
  description: "수경재배 도전 과정과 작물 성장 기록을 기록하고, 회원가입과 로그인으로 나만의 수경재배 글을 관리할 수 있다. 작물 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
