import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "신생아 용품 상점",
  description: "유아용품 상품과 안전 정보를 소개하고, 상품 이름으로 검색할 수 있다. 관리자가 상품을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
