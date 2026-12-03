import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캠핑 장비 상점",
  description: "캠핑 용품과 사용 후기를 소개하고, 용품 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 주문을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
