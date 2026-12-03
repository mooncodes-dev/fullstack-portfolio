import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "목공예가 포트폴리오 사이트",
  description: "목공예가의 목공 작업과 도구 이야기를 포트폴리오로 보여주고, 작품 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 목공 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
