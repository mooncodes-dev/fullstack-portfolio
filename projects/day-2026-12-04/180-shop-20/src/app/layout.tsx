import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 악기 온라인 상점",
  description: "여러 장인의 수제 악기와 악기 소품을 한곳에 모으고, 악기 이름으로 상품을 검색할 수 있다. 관리자가 상품을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
