import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "미니어처 작가 포트폴리오 사이트",
  description: "미니어처 작가의 미니어처 방과 소품을 포트폴리오로 보여주고, 작품 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 미니어처 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
