import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "반려동물 침대 상점",
  description: "반려동물용 침대와 쿠션을 판매하고, 상품 이름으로 검색할 수 있다. 관리자가 상품을 검수하고 주문을 관리할 수 있다. 회원가입과 로그인으로 구매자를 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
