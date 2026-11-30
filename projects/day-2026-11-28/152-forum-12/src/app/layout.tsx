import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사진 촬영 포럼",
  description: "사진 촬영 기법과 장비를 토론하고, 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
