import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "크리에이터 포트폴리오 플랫폼",
  description: "여러 크리에이터의 작품을 한곳에 모으고, 크리에이터 이름으로 작품을 검색할 수 있다. 관리자가 작품을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
