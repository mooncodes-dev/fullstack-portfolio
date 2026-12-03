import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 라탄 바구니 상점",
  description: "수제 라탄 바구니와 수납 소품을 판매하고, 바구니 사진을 파일로 업로드할 수 있다. 회원가입과 로그인으로 나만의 주문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
