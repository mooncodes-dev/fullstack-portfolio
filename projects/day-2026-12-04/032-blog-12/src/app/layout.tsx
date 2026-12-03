import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "아이와 함께하는 과학 실험 블로그",
  description: "아이와 함께하는 과학 실험과 결과를 블로그에 쓰고, 실험 이름으로 글을 검색할 수 있다. 회원가입과 로그인으로 나만의 실험 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
