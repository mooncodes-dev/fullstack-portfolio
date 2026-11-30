import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "전통 공예가 포트폴리오 플랫폼",
  description: "전통 공예가의 작품을 함께 보여주고, 작품 이름으로 검색할 수 있다. 관리자가 작품을 승인하고 공예가를 관리할 수 있다. 회원가입과 로그인으로 공예가를 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
