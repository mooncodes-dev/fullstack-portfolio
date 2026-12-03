import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "핸드메이드 주얼리 온라인 상점",
  description: "핸드메이드 주얼리와 귀걸이를 파는 상점으로, 주얼리 이름으로 상품을 검색할 수 있다. 회원가입과 로그인으로 나만의 관심 상품을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
