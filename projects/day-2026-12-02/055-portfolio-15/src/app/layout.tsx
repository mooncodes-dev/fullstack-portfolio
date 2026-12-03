import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "타투이스트 포트폴리오",
  description: "타투 작업물과 도안 모음을 소개하고, 도안 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 도안을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
