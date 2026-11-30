import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 핸드크림 상점",
  description: "직접 만든 핸드크림과 보습제를 판매하고, 회원가입과 로그인으로 나만의 주문을 관리할 수 있다. 방문자가 상품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
