import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "공예 워크숍 강사들 포트폴리오 사이트",
  description: "여러 공예 워크숍 강사의 수업과 작품을 한곳에 모으고, 공예 이름으로 프로젝트를 검색할 수 있다. 관리자가 프로젝트를 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
