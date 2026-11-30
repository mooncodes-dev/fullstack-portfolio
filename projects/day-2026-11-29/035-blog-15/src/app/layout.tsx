import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 반려동물 간식 만들기 블로그",
  description: "반려동물을 위해 직접 만드는 간식 레시피를 기록하고, 회원가입과 로그인으로 나만의 간식 글을 관리할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
