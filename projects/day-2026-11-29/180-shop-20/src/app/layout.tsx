import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 식품 종합 상점 플랫폼",
  description: "여러 판매자의 수제 식품을 함께 판매하고, 상품 이름으로 검색할 수 있다. 관리자가 상품을 검수하고 판매자를 관리할 수 있다. 회원가입과 로그인으로 판매자를 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
