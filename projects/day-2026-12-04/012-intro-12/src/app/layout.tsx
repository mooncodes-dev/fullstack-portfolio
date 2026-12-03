import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캠핑 마니아의 자기소개 페이지",
  description: "캠핑 마니아의 장비와 캠핑장 후기를 소개하고, 캠핑장 이름으로 소개글을 검색할 수 있다. 회원가입과 로그인으로 나만의 캠핑 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
