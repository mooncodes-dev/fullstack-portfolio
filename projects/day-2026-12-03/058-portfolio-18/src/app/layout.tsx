import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사진 기자 포트폴리오 사이트",
  description: "사진 기자의 현장 사진과 취재 기록을 포트폴리오로 보여주고, 사건 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 취재 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
