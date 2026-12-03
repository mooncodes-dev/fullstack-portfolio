import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "석공예 작가 포트폴리오 사이트",
  description: "석공예 작가의 돌 조각과 석재 이야기를 포트폴리오로 보여주고, 작품 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 석공예 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
