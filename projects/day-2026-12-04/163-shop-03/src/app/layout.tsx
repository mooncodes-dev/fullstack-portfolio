import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "천연 샴푸바 온라인 상점",
  description: "천연 샴푸바와 고체 화장품을 파는 상점으로, 샴푸바 이름으로 상품을 검색할 수 있다. 회원가입과 로그인으로 나만의 관심 상품을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
